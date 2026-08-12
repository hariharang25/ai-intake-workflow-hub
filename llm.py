import os
import json
import logging
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Pydantic models for structured output
class ActionItemModel(BaseModel):
    title: str
    routing: str  # "automatic", "review", "cannot_execute", "clarification"
    reason: str
    tool_name: str  # "draft_communication", "run_website_check", "create_task_record", "none"
    arg_recipient: str  # e.g., Sarah, sarah@acme.com, or "none"
    arg_subject: str  # e.g., Thank You, or "none"
    arg_purpose: str  # e.g., summarizes partnership chat, or "none"
    arg_tone: str  # e.g., professional, casual, or "none"
    arg_url: str  # e.g., hedamo.com, or "none"
    arg_task_title: str  # e.g., Review Website, or "none"
    arg_task_description: str  # e.g., Check headings and report, or "none"
    arg_task_assignee: str  # e.g., Operations Team, or "none"
    arg_task_priority: str  # e.g., medium, high, or "none"



class InterpretationModel(BaseModel):
    title: str
    summary: str
    priority: str  # "low", "medium", "high", "critical"
    deadline: str  # e.g., "7 days", "2026-08-19", "None"
    missing_information: str
    automation_potential: str
    human_confirmation_needed: str
    action_items: List[ActionItemModel]

def analyze_text(text: str) -> dict:
    """
    Parses unstructured input text and outputs structured JSON conforming to InterpretationModel.
    Checks environment for GEMINI_API_KEY first, then OPENAI_API_KEY.
    """
    # Reload environment variables in case they changed (via Settings screen)
    load_dotenv(override=True)
    
    gemini_key = os.getenv("GEMINI_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    
    if not gemini_key and not openai_key:
        raise ValueError(
            "No API keys configured. Please configure GEMINI_API_KEY or "
            "OPENAI_API_KEY in the environment or Settings panel."
        )

    system_instruction = (
        "You are an AI Intake Agent. Your job is to analyze unstructured work requests "
        "(emails, meeting notes, bugs, etc.), extract key information, and create an action plan.\n\n"
        "You MUST output a single JSON object conforming exactly to this structure:\n"
        "{\n"
        '  "title": "Descriptive title of the intake",\n'
        '  "summary": "Brief summary of the discussion/task",\n'
        '  "priority": "low, medium, high, or critical",\n'
        '  "deadline": "7 days, specific date, or None",\n'
        '  "missing_information": "Description of any missing critical details, or None",\n'
        '  "automation_potential": "Description of what can be automated",\n'
        '  "human_confirmation_needed": "Description of what needs human review",\n'
        '  "action_items": [\n'
        "    {\n"
        '      "title": "Brief title of the action item",\n'
        '      "routing": "automatic, review, cannot_execute, or clarification",\n'
        '      "reason": "Explanation for this routing decision",\n'
        '      "tool_name": "draft_communication, run_website_check, create_task_record, or none",\n'
        '      "arg_recipient": "sarah@acme.com (or name/email, or none)",\n'
        '      "arg_subject": "subject line (or none)",\n'
        '      "arg_purpose": "purpose of email (or none)",\n'
        '      "arg_tone": "professional (or none)",\n'
        '      "arg_url": "hedamo.com (or website url, or none)",\n'
        '      "arg_task_title": "task title (or none)",\n'
        '      "arg_task_description": "task description (or none)",\n'
        '      "arg_task_assignee": "assignee name (or none)",\n'
        '      "arg_task_priority": "task priority (or none)"\n'
        "    }\n"
        "  ]\n"
        "}\n\n"
        "Rules for Tool Mapping:\n"
        "1. Map to 'run_website_check' tool if a website check/review is needed. Populate the 'arg_url' field (e.g., 'hedamo.com') and set all other 'arg_' fields to 'none'.\n"
        "2. Map to 'draft_communication' if an email, thank-you, or update draft is requested. Populate 'arg_recipient', 'arg_subject', 'arg_purpose', and 'arg_tone', and set all other 'arg_' fields to 'none'.\n"
        "3. Map to 'create_task_record' if a task record or persistent storage logging is required. Populate 'arg_task_title', 'arg_task_description', 'arg_task_assignee', and 'arg_task_priority', and set all other 'arg_' fields to 'none'.\n"
        "4. If no tool is appropriate or needed for the action item, set 'tool_name' to 'none' and set ALL 'arg_' fields to 'none'.\n"
        "5. Set routing as follows:\n"
        "   - 'automatic': Use for tasks that are low-risk and can run immediately (e.g., website check or creating a database record).\n"
        "   - 'review': Use for communication drafts or action items that require human preview, editing, or confirmation.\n"
        "   - 'cannot_execute': Use if a task requires tools we don't have (e.g. sending a physical package, doing financial transactions).\n"
        "   - 'clarification': Use if critical details (e.g., recipient, URL, deadlines) are missing and must be clarified before proceeding.\n\n"
        "For Scenario 3 ('Please take care of the documentation and send it to everyone before the meeting'), "
        "identify that the recipients, documentation file/topic, and meeting details are missing, set 'missing_information' "
        "accordingly, and route the action items to 'clarification'."
    )

    if gemini_key:
        logger.info("Using Gemini LLM for analysis")
        try:
            import google.generativeai as genai
            genai.configure(api_key=gemini_key)
            
            # Using gemini-3.5-flash which is fast and supports JSON schema
            model = genai.GenerativeModel(
                model_name="gemini-3.5-flash",
                generation_config={
                    "response_mime_type": "application/json",
                },
                system_instruction=system_instruction
            )

            
            response = model.generate_content(text)
            logger.info(f"Gemini raw response text: {response.text}")
            raw_text = response.text.strip()
            try:
                parsed_json = json.loads(raw_text)
            except json.JSONDecodeError:
                logger.info("JSON standard load failed; attempting raw_decode recovery")
                decoder = json.JSONDecoder()
                parsed_json, _ = decoder.raw_decode(raw_text)
            return parsed_json


            
        except Exception as e:
            logger.error(f"Gemini generation error: {e}")
            # If OpenAI key is also available, we can fallback, otherwise raise
            if not openai_key:
                raise e
            logger.info("Gemini failed; falling back to OpenAI")

    if openai_key:
        logger.info("Using OpenAI LLM for analysis")
        try:
            from openai import OpenAI
            client = OpenAI(api_key=openai_key)
            
            # Request structured output from gpt-4o-mini
            response = client.beta.chat.completions.parse(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_instruction},
                    {"role": "user", "content": text}
                ],
                response_format=InterpretationModel
            )
            
            # Retrieve structured response
            parsed_data = response.choices[0].message.parsed
            if parsed_data:
                # Convert Pydantic object back to dict
                return parsed_data.dict()
            else:
                raw_content = response.choices[0].message.content
                return json.loads(raw_content)
                
        except Exception as e:
            logger.error(f"OpenAI generation error: {e}")
            raise e

    raise ValueError("Failed to analyze text: no configured LLM service could be reached.")
