import gradio as gr
import requests
from typing import Tuple

# FastAPI backend URL
API_URL = "http://localhost:8000"

# Global log history for accumulating performance logs
log_history = []


def load_content(content: str, is_url: bool) -> str:
    """Load content (text or URL) into knowledge base."""
    if not content.strip():
        return "❌ Please enter content or URL"
    
    try:
        # Determine source_id
        source_id = content if is_url else "text_input"
        
        response = requests.post(
            f"{API_URL}/knowledge-base",
            json={
                "content": content,
                "source_id": source_id,
                "is_url": is_url
            },
            timeout=60
        )
        
        if response.status_code == 200:
            data = response.json()
            if data["success"]:
                chunk_info = f" ({data['chunk_count']} chunks)" if data.get('chunk_count') else ""
                return f"✅ {data['message']}{chunk_info}"
            else:
                return f"❌ {data['message']}"
        else:
            return f"❌ API error: {response.status_code}"
            
    except requests.exceptions.ConnectionError:
        return "❌ Cannot connect to API. Is the server running? (uv run uvicorn app.main:app --reload)"
    except Exception as e:
        return f"❌ Error: {str(e)}"


def ask_question(question: str) -> Tuple[str, str, dict]:
    """Ask a question and get answer + performance log + metrics."""
    if not question.strip():
        return "❌ Please enter a question", "", {}
    
    try:
        response = requests.post(
            f"{API_URL}/query",
            json={"query": question},
            timeout=120
        )
        
        if response.status_code == 200:
            data = response.json()
            answer = data["answer"]
            log_entry = data["log_entry"]
            metrics = data.get("metrics", {})
            
            # Accumulate logs in history
            log_history.append(log_entry)
            accumulated_logs = "\n".join(log_history)
            
            return answer, accumulated_logs, metrics
        else:
            return f"❌ API error: {response.status_code}", "", {}
    except requests.exceptions.ConnectionError:
        return "❌ Cannot connect to API. Is the server running?", "", {}
    except Exception as e:
        return f"❌ Error: {str(e)}", "", {}


def get_status() -> str:
    """Get API health status."""
    try:
        response = requests.get(f"{API_URL}/health", timeout=5)
        if response.status_code == 200:
            data = response.json()
            if data.get("current_source"):
                return f"✅ Ready | Source: {data['current_source']}"
            else:
                return "⏳ No content loaded"
        else:
            return "❌ API unhealthy"
    except:
        return "❌ API not running"


# Create Gradio interface (cloned from demo.py)
with gr.Blocks(title="Semantic Cache Agent") as demo:
    gr.Markdown("# Semantic Cache Agent with RAG")
    gr.Markdown("Semantic caching builds intelligence progressively as you ask more questions.")
    
    # Load content section
    gr.Markdown("## Load Web Content or Text")
    
    with gr.Row():
        content_input = gr.Textbox(
            label="Content",
            placeholder="Enter URL (https://...) or paste text directly",
            lines=3
        )
    
    with gr.Row():
        is_url_checkbox = gr.Checkbox(label="This is a URL", value=True)
        load_btn = gr.Button("Process Content", variant="primary")
    
    status_output = gr.Textbox(
        label="Status",
        interactive=False,
        lines=2,
        max_lines=6
    )
    
    # Ask question section
    gr.Markdown("## Ask Research Questions")
    
    question_input = gr.Textbox(
        label="Research Question",
        placeholder="What are the main points discussed in this content?",
        lines=2,
        max_lines=6
    )
    
    ask_btn = gr.Button("Ask Question", variant="primary")
    
    # Answer output
    gr.Markdown("## Answer")
    answer_output = gr.Textbox(
        interactive=False,
        lines=10,
        max_lines=1000,
        show_label=False
    )
    
    # Metrics output (detailed)
    with gr.Accordion("📊 Query Metrics (Detailed)", open=False):
        metrics_output = gr.JSON(
            label="Query Performance Metrics",
            value={}
        )
    
    # Performance log
    gr.Markdown("## Performance Log")
    gr.Markdown("*Format: #Run | Time | Latency | Cache Hits | LLM Calls | Tokens | Question*")
    log_output = gr.Textbox(
        interactive=False,
        lines=8,
        max_lines=1000,
        show_label=False,
        placeholder="Performance metrics will appear here after each query..."
    )
    
    # Wire up event handlers
    load_btn.click(
        fn=load_content,
        inputs=[content_input, is_url_checkbox],
        outputs=[status_output]
    )
    
    ask_btn.click(
        fn=ask_question,
        inputs=[question_input],
        outputs=[answer_output, log_output, metrics_output]
    )
    
    demo.load(fn=get_status, outputs=[status_output])


if __name__ == "__main__":
    print("🚀 Starting Gradio UI...")
    print("📡 Connecting to FastAPI backend at", API_URL)
    print("⚠️  Make sure the API is running: uv run python -m fastapi dev app/main.py --port 8000")
    print()
    print("👉 Open in browser: http://localhost:7860")
    print()
    demo.launch(server_name="0.0.0.0", server_port=7860, share=False, show_error=True)
