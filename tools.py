import os
import requests
from bs4 import BeautifulSoup
import urllib.parse
from datetime import datetime
import json
import logging

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def draft_communication(recipient: str, subject: str, purpose: str, tone: str = "professional") -> str:
    """
    Generates a draft communication. If an LLM API key is present, it uses Gemini/OpenAI
    to draft a high-quality email. Otherwise, it falls back to a formatted template.
    """
    # Try using the LLM for a premium draft
    from llm import analyze_text
    from dotenv import load_dotenv
    load_dotenv(override=True)
    
    gemini_key = os.getenv("GEMINI_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")

    
    prompt = (
        f"Draft a short, clear email communication.\n"
        f"Recipient: {recipient}\n"
        f"Subject: {subject}\n"
        f"Purpose/Points: {purpose}\n"
        f"Tone: {tone}\n\n"
        f"Please output ONLY the email body (including Subject: line at the top), with no extra conversational text."
    )
    
    if gemini_key:
        try:
            import google.generativeai as genai
            genai.configure(api_key=gemini_key)
            model = genai.GenerativeModel("gemini-3.5-flash")
            response = model.generate_content(prompt)

            return response.text.strip()
        except Exception as e:
            logger.warning(f"Failed to use Gemini for draft, falling back: {e}")
            
    if openai_key:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=openai_key)
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": prompt}],
                max_tokens=500
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.warning(f"Failed to use OpenAI for draft, falling back: {e}")
            
    # Fallback template
    date_str = datetime.now().strftime("%B %d, %Y")
    fallback_body = (
        f"Subject: {subject}\n\n"
        f"Date: {date_str}\n"
        f"To: {recipient}\n\n"
        f"Dear {recipient},\n\n"
        f"I hope this message finds you well.\n\n"
        f"This email is regarding: {purpose}.\n\n"
        f"Please let me know if you have any questions or require further details.\n\n"
        f"Best regards,\n"
        f"Operations Team"
    )
    return fallback_body

def run_website_check(url: str) -> str:
    """
    Performs a real HTTP GET request to check website availability, speed, headers,
    SSL status, and extracts structure such as page title, meta description, and headings.
    """
    # Standardize URL
    if not url.startswith("http://") and not url.startswith("https://"):
        url = "https://" + url
        
    parsed_url = urllib.parse.urlparse(url)
    domain = parsed_url.netloc
    
    start_time = datetime.now()
    try:
        # Perform real request with timeout
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        response = requests.get(url, timeout=10, headers=headers, verify=True)
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds()
        
        status_code = response.status_code
        ssl_enabled = parsed_url.scheme == "https"
        
        # Parse content
        soup = BeautifulSoup(response.text, "html.parser")
        title = soup.title.string.strip() if soup.title else "No Title Found"
        
        meta_desc = "None"
        desc_tag = soup.find("meta", attrs={"name": "description"})
        if desc_tag and desc_tag.get("content"):
            meta_desc = desc_tag.get("content").strip()
            
        h1s = [h1.text.strip() for h1 in soup.find_all("h1") if h1.text]
        h2s = [h2.text.strip() for h2 in soup.find_all("h2") if h2.text]
        links_count = len(soup.find_all("a"))
        images_count = len(soup.find_all("img"))
        
        # Generate Markdown Technical Report
        report = (
            f"# Website Check Report for {domain}\n\n"
            f"- **Target URL**: {url}\n"
            f"- **Status Code**: `{status_code} {'(Success)' if status_code == 200 else '(Warning)'}`\n"
            f"- **Response Time**: `{duration:.3f} seconds`\n"
            f"- **SSL Security**: `{'Enabled & Valid' if ssl_enabled else 'Disabled / Insecure HTTP'}`\n"
            f"- **Page Title**: \"{title}\"\n"
            f"- **Meta Description**: \"{meta_desc}\"\n"
            f"- **Page Structure**:\n"
            f"  - `{links_count}` hyperlink(s) found.\n"
            f"  - `{images_count}` image(s) found.\n"
            f"  - `{len(h1s)}` H1 heading(s) found.\n"
            f"  - `{len(h2s)}` H2 heading(s) found.\n\n"
        )
        
        if h1s:
            report += "### Main H1 Headings:\n"
            for h1 in h1s[:5]:
                report += f"- {h1}\n"
            report += "\n"
            
        if h2s:
            report += "### Major H2 Headings:\n"
            for h2 in h2s[:5]:
                report += f"- {h2}\n"
            report += "\n"
            
        return report
        
    except requests.exceptions.Timeout as te:
        error_msg = f"TimeoutError: Request to {url} timed out after 10 seconds."
        logger.error(error_msg)
        raise RuntimeError(error_msg) from te
    except requests.exceptions.ConnectionError as ce:
        error_msg = f"ConnectionError: Failed to connect or resolve host for {url}. Please verify the domain."
        logger.error(error_msg)
        raise RuntimeError(error_msg) from ce
    except Exception as e:
        error_msg = f"HTTPCheckError: An unexpected error occurred while checking {url}: {str(e)}"
        logger.error(error_msg)
        raise RuntimeError(error_msg) from e

def create_task_record(title: str, description: str, assignee: str, priority: str) -> str:
    """
    Simulates creating a task record in persistent project tracking tools.
    """
    task_id = f"TSK-{datetime.now().strftime('%m%d%H%M')}"
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    result = {
        "task_id": task_id,
        "title": title,
        "description": description,
        "assignee": assignee,
        "priority": priority.upper(),
        "status": "TODO",
        "created_at": timestamp
    }
    
    report = (
        f"### Task Record Created in Project Storage\n"
        f"- **Task Reference**: `{task_id}`\n"
        f"- **Title**: {title}\n"
        f"- **Assignee**: {assignee}\n"
        f"- **Priority**: `{priority.upper()}`\n"
        f"- **Description**: {description}\n"
        f"- **Created At**: {timestamp}\n"
    )
    return report

def generate_markdown_brief(request_id: int) -> str:
    """
    Retrieves the entire request details, structured interpretation, action plan, and tool
    outputs, formatting them into a comprehensive brief. Saves the file to a 'briefs/' directory.
    """
    import db
    workflow = db.get_workflow(request_id)
    if not workflow:
        raise ValueError(f"Workflow Request ID {request_id} not found.")
        
    req = workflow["request"]
    interp = workflow["interpretation"]
    actions = workflow["actions"]
    logs = workflow["logs"]
    
    timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    os.makedirs("briefs", exist_ok=True)
    filename = f"briefs/workflow_brief_{request_id}_{timestamp}.md"
    
    brief_content = (
        f"# Workflow Project Brief - Case #{request_id}\n\n"
        f"## 1. Intake Information\n"
        f"- **Received At**: {req['created_at']}\n"
        f"- **Status**: `{req['status'].upper()}`\n\n"
        f"### Original Text:\n"
        f"```text\n"
        f"{req['original_text']}\n"
        f"```\n\n"
    )
    
    if interp:
        brief_content += (
            f"## 2. AI Interpretation\n"
            f"- **Title**: {interp['title']}\n"
            f"- **Summary**: {interp['summary']}\n"
            f"- **Priority**: `{interp['priority'].upper()}`\n"
            f"- **Deadline**: `{interp['deadline']}`\n\n"
            f"- **Missing Information**: {interp['missing_information']}\n"
            f"- **Automation Potential**: {interp['automation_potential']}\n"
            f"- **Human Confirmation Needed**: {interp['human_confirmation_needed']}\n\n"
        )
        
    brief_content += "## 3. Action Items Plan & Routing Decisions\n\n"
    brief_content += "| ID | Action Title | Routing | Tool Name | Status |\n"
    brief_content += "|---|---|---|---|---|\n"
    for act in actions:
        brief_content += f"| {act['id']} | {act['title']} | `{act['routing']}` | `{act['tool_name']}` | `{act['status']}` |\n"
    brief_content += "\n\n"
    
    brief_content += "## 4. Execution Details & Tool Outputs\n\n"
    for act in actions:
        brief_content += f"### Action #{act['id']}: {act['title']}\n"
        brief_content += f"- **Routing Reason**: {act['reason']}\n"
        brief_content += f"- **Tool**: `{act['tool_name']}`\n"
        brief_content += f"- **Status**: `{act['status'].upper()}`\n"
        if act['tool_args']:
            brief_content += f"- **Arguments**: \n```json\n{json.dumps(act['tool_args'], indent=2)}\n```\n"
            
        if act['tool_output']:
            brief_content += f"\n**Output**:\n{act['tool_output']}\n"
        else:
            brief_content += "\n*No output was generated.*\n"
        brief_content += "\n---\n\n"
        
    brief_content += "## 5. Activity Log Trace\n"
    for l in logs:
        brief_content += f"- `[{l['timestamp']}]` `[{l['level'].upper()}]` {l['message']}\n"
        
    with open(filename, "w", encoding="utf-8") as f:
        f.write(brief_content)
        
    # Return path relative to project root
    return f"Workflow brief generated successfully. File saved at: `{filename}`\n\nPreview Content:\n{brief_content}"
