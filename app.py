import os
import json
import traceback
import logging
from fastapi import FastAPI, HTTPException, Body
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, Any, Optional
from dotenv import load_dotenv, set_key

import db
import llm
import tools

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="AI Work Intake & Automation Hub")

# CORS middleware for testing
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class IntakeRequest(BaseModel):
    text: str

class SettingsRequest(BaseModel):
    gemini_api_key: Optional[str] = None
    openai_api_key: Optional[str] = None

class ActionEditRequest(BaseModel):
    tool_args: Dict[str, Any]

def execute_tool_safe(action_id: int, request_id: int, tool_name: str, args: dict) -> str:
    """
    Runs the corresponding tool by name, logs progress, updates action status.
    """
    db.update_action_item_status(action_id, "running")
    db.add_log(request_id, f"Executing tool '{tool_name}' with args: {json.dumps(args)}", "info")
    
    try:
        if tool_name == "draft_communication":
            output = tools.draft_communication(
                recipient=args.get("recipient", "Unknown"),
                subject=args.get("subject", "General Discussion Summary"),
                purpose=args.get("purpose", ""),
                tone=args.get("tone", "professional")
            )
        elif tool_name == "run_website_check":
            output = tools.run_website_check(
                url=args.get("url", "")
            )
        elif tool_name == "create_task_record":
            output = tools.create_task_record(
                title=args.get("title", "Task Record"),
                description=args.get("description", ""),
                assignee=args.get("assignee", "Operations Team"),
                priority=args.get("priority", "medium")
            )
        elif tool_name == "generate_markdown_brief":
            output = tools.generate_markdown_brief(
                request_id=request_id
            )
        else:
            raise ValueError(f"Unknown tool name: {tool_name}")
            
        db.update_action_item_status(action_id, "completed", tool_output=output)
        db.add_log(request_id, f"Successfully executed tool '{tool_name}'", "info")
        return output
        
    except Exception as e:
        error_msg = f"Tool failure in '{tool_name}': {str(e)}"
        logger.error(error_msg)
        db.update_action_item_status(action_id, "failed", tool_output=error_msg)
        db.add_log(request_id, error_msg, "error")
        return error_msg

def check_and_finalize_workflow(request_id: int):
    """
    Checks if all actions are resolved and updates the request status accordingly.
    If all resolved, auto-runs the markdown brief generator.
    """
    workflow = db.get_workflow(request_id)
    if not workflow:
        return
        
    actions = workflow["actions"]
    all_resolved = True
    has_failed = False
    
    for act in actions:
        if act["routing"] in ("cannot_execute", "clarification"):
            # These are considered blocked or requiring user response
            continue
        if act["status"] in ("pending", "running"):
            all_resolved = False
            break
        if act["status"] in ("failed"):
            has_failed = True
            
    if all_resolved:
        # Check if we should generate a summary brief
        # See if there's already a markdown brief action
        brief_exists = any(act["tool_name"] == "generate_markdown_brief" for act in actions)
        
        # If not, let's create a brief document automatically
        db.add_log(request_id, "All active tasks resolved. Finalizing workflow brief.", "info")
        try:
            tools.generate_markdown_brief(request_id)
            db.add_log(request_id, "Workflow brief saved under 'briefs/' folder.", "info")
        except Exception as e:
            db.add_log(request_id, f"Failed to generate final brief: {e}", "warning")
            
        final_status = "failed" if has_failed else "completed"
        db.update_request_status(request_id, final_status)
        db.add_log(request_id, f"Workflow status updated to '{final_status.upper()}'", "info")

@app.post("/api/intake")
def process_intake(payload: IntakeRequest):
    """
    Handles unstructured input, calls LLM for interpretation & planning,
    saves structured outputs to SQLite, and runs automatic tasks immediately.
    """
    logger.info(f"Received intake request: {payload.text[:100]}...")
    request_id = db.add_request(payload.text)
    db.add_log(request_id, "Started processing unstructured text intake", "info")
    
    try:
        # 1. LLM Analysis
        structured_data = llm.analyze_text(payload.text)
        db.add_log(request_id, "AI completed analysis and structuring", "info")
        
        # 2. Save Interpretation
        db.add_interpretation(
            request_id=request_id,
            title=structured_data.get("title", "Structured Workflow"),
            summary=structured_data.get("summary", ""),
            priority=structured_data.get("priority", "medium"),
            deadline=structured_data.get("deadline", "None"),
            missing_info=structured_data.get("missing_information", "None"),
            auto_potential=structured_data.get("automation_potential", ""),
            human_confirm=structured_data.get("human_confirmation_needed", "")
        )
        
        # Log missing info if found
        missing_info = structured_data.get("missing_information", "None")
        if missing_info != "None":
            db.add_log(request_id, f"AI flagged missing information: {missing_info}", "warning")
            db.update_request_status(request_id, "pending")
            
        # 3. Queue Action Items
        actions = structured_data.get("action_items", [])
        if not actions:
            db.add_log(request_id, "No action items extracted by AI", "warning")
            db.update_request_status(request_id, "completed")
            return db.get_workflow(request_id)
            
        has_review_items = False
        for act in actions:
            routing = act.get("routing", "review")
            tool_name = act.get("tool_name")
            if tool_name == "none" or not tool_name:
                tool_name = None
                tool_args = {}
            else:
                if tool_name == "draft_communication":
                    tool_args = {
                        "recipient": act.get("arg_recipient"),
                        "subject": act.get("arg_subject"),
                        "purpose": act.get("arg_purpose"),
                        "tone": act.get("arg_tone")
                    }
                elif tool_name == "run_website_check":
                    tool_args = {
                        "url": act.get("arg_url")
                    }
                elif tool_name == "create_task_record":
                    tool_args = {
                        "title": act.get("arg_task_title"),
                        "description": act.get("arg_task_description"),
                        "assignee": act.get("arg_task_assignee"),
                        "priority": act.get("arg_task_priority")
                    }
                else:
                    tool_args = {}


            title = act.get("title", "Action Item")
            reason = act.get("reason", "None")
            
            # Map tools to action records
            status = "pending"
            if routing in ("cannot_execute", "clarification"):
                status = "failed" if routing == "cannot_execute" else "pending"
                db.add_log(request_id, f"Action item '{title}' routed to: {routing.upper()}. Reason: {reason}", "warning")
            elif routing == "review":
                has_review_items = True
                db.add_log(request_id, f"Action item '{title}' queued for Human Review. Reason: {reason}", "info")
            elif routing == "automatic":
                db.add_log(request_id, f"Action item '{title}' routed for Automatic Execution. Reason: {reason}", "info")
                status = "pending"
                
            action_id = db.add_action_item(
                request_id=request_id,
                title=title,
                routing=routing,
                reason=reason,
                tool_name=tool_name,
                tool_args=tool_args,
                status=status
            )
            
            # 4. Immediate execution of automatic actions
            if routing == "automatic" and tool_name:
                execute_tool_safe(action_id, request_id, tool_name, tool_args)
                
        # Set request status based on actions
        if missing_info != "None":
            db.update_request_status(request_id, "pending") # Needs clarification
        elif has_review_items:
            db.update_request_status(request_id, "review")
        else:
            db.update_request_status(request_id, "completed")
            
        # Run final checks
        check_and_finalize_workflow(request_id)
        
        return db.get_workflow(request_id)
        
    except Exception as e:
        error_trace = traceback.format_exc()
        logger.error(f"Failed to process intake: {error_trace}")
        db.update_request_status(request_id, "failed")
        db.add_log(request_id, f"Intake process failed: {str(e)}", "error")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/workflows")
def list_workflows():
    return db.get_all_workflows()

@app.get("/api/workflows/{request_id}")
def get_workflow_detail(request_id: int):
    detail = db.get_workflow(request_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Workflow not found")
    return detail

@app.post("/api/actions/{action_id}/approve")
def approve_action(action_id: int):
    """
    Human-in-the-loop: Approve an action. Runs the tool immediately.
    """
    action = db.get_action_item(action_id)
    if not action:
        raise HTTPException(status_code=404, detail="Action item not found")
    if action["status"] not in ("pending", "failed"):
        raise HTTPException(status_code=400, detail=f"Action is in status '{action['status']}' and cannot be approved")
        
    request_id = action["request_id"]
    db.add_log(request_id, f"Human Approved Action #{action_id}: '{action['title']}'", "info")
    
    if action["tool_name"]:
        execute_tool_safe(action_id, request_id, action["tool_name"], action["tool_args"])
    else:
        # Standard manual verification complete
        db.update_action_item_status(action_id, "completed", tool_output="Manually marked complete.")
        db.add_log(request_id, f"Action #{action_id} completed manually.", "info")
        
    check_and_finalize_workflow(request_id)
    return db.get_workflow(request_id)

@app.post("/api/actions/{action_id}/reject")
def reject_action(action_id: int):
    """
    Human-in-the-loop: Reject an action. Cancels execution.
    """
    action = db.get_action_item(action_id)
    if not action:
        raise HTTPException(status_code=404, detail="Action item not found")
        
    request_id = action["request_id"]
    db.add_log(request_id, f"Human Rejected Action #{action_id}: '{action['title']}'", "warning")
    db.update_action_item_status(action_id, "rejected", tool_output="Action item rejected by Human review.")
    
    check_and_finalize_workflow(request_id)
    return db.get_workflow(request_id)

@app.post("/api/actions/{action_id}/edit")
def edit_and_run_action(action_id: int, payload: ActionEditRequest):
    """
    Human-in-the-loop: Edit action arguments and trigger execution.
    """
    action = db.get_action_item(action_id)
    if not action:
        raise HTTPException(status_code=404, detail="Action item not found")
        
    request_id = action["request_id"]
    db.add_log(request_id, f"Human edited tool arguments for Action #{action_id}", "info")
    
    db.update_action_item_args(action_id, payload.tool_args)
    if action["tool_name"]:
        execute_tool_safe(action_id, request_id, action["tool_name"], payload.tool_args)
    else:
        db.update_action_item_status(action_id, "completed", tool_output=f"Edited & manually completed. Args: {json.dumps(payload.tool_args)}")
        
    check_and_finalize_workflow(request_id)
    return db.get_workflow(request_id)

@app.get("/api/logs")
def get_activity_logs(request_id: Optional[int] = None):
    return db.get_logs(request_id)

@app.get("/api/settings")
def get_settings():
    """
    Checks if API keys are set in the backend environment.
    """
    load_dotenv(override=True)
    return {
        "gemini_api_key_configured": bool(os.getenv("GEMINI_API_KEY")),
        "openai_api_key_configured": bool(os.getenv("OPENAI_API_KEY"))
    }

@app.post("/api/settings")
def update_settings(payload: SettingsRequest):
    """
    Validates and writes API keys directly to the local .env file.
    This resolves credential/API key path loading errors.
    """
    env_file_path = ".env"
    
    if payload.gemini_api_key is not None:
        key_val = payload.gemini_api_key.strip()
        set_key(env_file_path, "GEMINI_API_KEY", key_val)
        os.environ["GEMINI_API_KEY"] = key_val
        logger.info("Saved GEMINI_API_KEY to .env file.")
        
    if payload.openai_api_key is not None:
        key_val = payload.openai_api_key.strip()
        set_key(env_file_path, "OPENAI_API_KEY", key_val)
        os.environ["OPENAI_API_KEY"] = key_val
        logger.info("Saved OPENAI_API_KEY to .env file.")
        
    load_dotenv(override=True)
    return {"status": "success", "message": "API keys saved to .env and loaded successfully."}

# Mount briefs and static folder for Frontend
os.makedirs("briefs", exist_ok=True)
app.mount("/briefs", StaticFiles(directory="briefs"), name="briefs")

os.makedirs("static", exist_ok=True)
app.mount("/", StaticFiles(directory="static", html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    # Make sure database is initialised
    db.init_db()
    uvicorn.run(app, host="127.0.0.1", port=8000)
