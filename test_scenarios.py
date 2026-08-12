import os
import json
import sys
from dotenv import load_dotenv

import db
import llm
import tools

# Load env variables
load_dotenv(override=True)

SCENARIOS = {
    1: {
        "name": "Routine Business Work",
        "text": "Hi, I had a great chat with Sarah from Acme Corp today. They are interested in partner integration. Please summarize our discussion points, extract the follow-up tasks, draft a nice professional thank-you email to sarah@acme.com, and set a reminder in 7 days to follow up on the proposal status."
    },
    2: {
        "name": "Product / Website Work",
        "text": "Review hedamo.com, run whatever automated checks your prototype actually supports, and produce a short technical report. Do not claim checks that your system cannot actually perform."
    },
    3: {
        "name": "Ambiguous Request",
        "text": "Please take care of the documentation and send it to everyone before the meeting."
    }
}

def run_scenario(number):
    print("=" * 60)
    print(f"RUNNING SCENARIO {number}: {SCENARIOS[number]['name']}")
    print("=" * 60)
    text = SCENARIOS[number]["text"]
    print(f"Input Text:\n\"{text}\"\n")
    
    # Check keys
    gemini_key = os.getenv("GEMINI_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    if not gemini_key and not openai_key:
        print("ERROR: Neither GEMINI_API_KEY nor OPENAI_API_KEY is set in your .env file.")
        print("Please configure one in a .env file in this directory or run the FastAPI app and use the UI Settings page.")
        return False
        
    try:
        # Initialize DB just in case
        db.init_db()
        
        # 1. Add request
        request_id = db.add_request(text)
        db.add_log(request_id, f"Running offline test scenario {number}", "info")
        
        # 2. Analyze
        print("Analyzing with LLM...")
        analysis = llm.analyze_text(text)
        
        # Save interpretation
        db.add_interpretation(
            request_id=request_id,
            title=analysis.get("title", f"Scenario {number} Workflow"),
            summary=analysis.get("summary", ""),
            priority=analysis.get("priority", "medium"),
            deadline=analysis.get("deadline", "None"),
            missing_info=analysis.get("missing_information", "None"),
            auto_potential=analysis.get("automation_potential", ""),
            human_confirm=analysis.get("human_confirmation_needed", "")
        )
        
        print("\n--- Structured AI Interpretation ---")
        print(f"Title: {analysis.get('title')}")
        print(f"Summary: {analysis.get('summary')}")
        print(f"Priority: {analysis.get('priority')}")
        print(f"Deadline: {analysis.get('deadline')}")
        print(f"Missing Info: {analysis.get('missing_information')}")
        print(f"Automation Potential: {analysis.get('automation_potential')}")
        print(f"Human Confirm Needed: {analysis.get('human_confirmation_needed')}")
        print("-" * 36)
        
        # 3. Actions and Tools
        print("\n--- Action Routing Plan ---")
        actions = analysis.get("action_items", [])
        for act in actions:
            routing = act.get("routing", "review")
            title = act.get("title", "Action Item")
            reason = act.get("reason", "None")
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


            
            print(f"\nAction: {title}")
            print(f"  Routing: {routing.upper()} (Reason: {reason})")
            print(f"  Tool: {tool_name} (Args: {json.dumps(tool_args)})")
            
            # Save Action Item to DB
            action_id = db.add_action_item(
                request_id=request_id,
                title=title,
                routing=routing,
                reason=reason,
                tool_name=tool_name,
                tool_args=tool_args,
                status="pending"
            )
            
            # Run Automatic Tools immediately in tests
            if routing == "automatic" and tool_name:
                print("  Executing automatic tool...")
                db.update_action_item_status(action_id, "running")
                try:
                    if tool_name == "run_website_check":
                        out = tools.run_website_check(tool_args.get("url"))
                    elif tool_name == "create_task_record":
                        out = tools.create_task_record(
                            title=tool_args.get("title", "Task"),
                            description=tool_args.get("description", ""),
                            assignee=tool_args.get("assignee", "Test Runner"),
                            priority=tool_args.get("priority", "medium")
                        )
                    elif tool_name == "draft_communication":
                        out = tools.draft_communication(
                            recipient=tool_args.get("recipient"),
                            subject=tool_args.get("subject"),
                            purpose=tool_args.get("purpose"),
                            tone=tool_args.get("tone", "professional")
                        )
                    else:
                        out = f"Unsupported test runner tool: {tool_name}"
                        
                    db.update_action_item_status(action_id, "completed", tool_output=out)
                    db.add_log(request_id, f"Auto-tool execution success for '{tool_name}'", "info")
                    print(f"  Tool Output:\n{out}")
                except Exception as ex:
                    print(f"  Tool Execution FAILED: {ex}")
                    db.update_action_item_status(action_id, "failed", tool_output=str(ex))
                    db.add_log(request_id, f"Auto-tool execution failed for '{tool_name}': {ex}", "error")
            else:
                print("  (Requires manual approval or clarification - not executed in offline test)")
                
        # Generate Markdown brief representing current state
        brief_msg = tools.generate_markdown_brief(request_id)
        print(f"\nBrief Status: {brief_msg.split('Preview')[0]}")
        
        # Save JSON output evidence
        os.makedirs("test_outputs", exist_ok=True)
        out_path = f"test_outputs/scenario_{number}.json"
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(analysis, f, indent=4)
        print(f"Saved structured JSON output evidence to: {out_path}")
        
        db.update_request_status(request_id, "review" if number != 2 else "completed")
        print("\nSCENARIO COMPLETED SUCCESSFULLY\n")
        return True
        
    except Exception as e:
        print(f"FAILED TO EXECUTE SCENARIO {number}: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    print("AI Workflow Intake System - Offline Scenario Test Runner")
    print("=" * 60)
    
    # Run all or specific
    args = sys.argv[1:]
    if args:
        for arg in args:
            try:
                num = int(arg)
                if num in SCENARIOS:
                    run_scenario(num)
                else:
                    print(f"Invalid scenario number: {num}")
            except ValueError:
                print(f"Usage: python test_scenarios.py [1|2|3]")
    else:
        # Run all
        success_count = 0
        for i in [1, 2, 3]:
            if run_scenario(i):
                success_count += 1
        print("=" * 60)
        print(f"Test Run Completed. {success_count}/3 scenarios executed.")
