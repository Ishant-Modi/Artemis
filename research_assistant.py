import os
import sys
import time
import re
import argparse
import traceback
from typing import Optional, Tuple
from dotenv import load_dotenv
from phi.assistant import Assistant
from phi.llm.groq import Groq
from phi.tools.duckduckgo import DuckDuckGo
from phi.tools.file import FileTools
from prompts import description, instructions, generate_research_query
from tavily_search_tool import TavilySearch
from pdf_generator_tool import PDFGeneratorTool

load_dotenv()

# Validate required API key
api_key = os.getenv("GROQ_API_KEY", "").strip()
if not api_key or api_key in {"\"\"", "YOUR_API_KEY_HERE"}:
    print("ERROR: Missing GROQ_API_KEY")
    print("Add your key to the .env file in the project root, e.g.:")
    print("GROQ_API_KEY=sk_... (from https://console.groq.com/keys)")
    print("Then re-run: python research_assistant.py")
    sys.exit(1)

# Check for optional Tavily API key (fallback to DuckDuckGo if not provided)
tavily_key = os.getenv("TAVILY_API_KEY", "").strip()
use_tavily = tavily_key and tavily_key not in {"\"\"", "YOUR_API_KEY_HERE"}


class RateLimitedDuckDuckGo(DuckDuckGo):
    """DuckDuckGo search tool with rate limiting protection."""
    
    def __init__(self, fixed_max_results: int = 5, delay_seconds: float = 3.0):
        super().__init__(fixed_max_results=fixed_max_results)
        self.delay_seconds = delay_seconds
        self.last_call_time = 0
    
    def _apply_rate_limit(self):
        """Apply rate limiting delay before making API call."""
        current_time = time.time()
        time_since_last_call = current_time - self.last_call_time
        if time_since_last_call < self.delay_seconds:
            wait_time = self.delay_seconds - time_since_last_call
            print(f"Waiting {wait_time:.1f} seconds to avoid rate limits...")
            time.sleep(wait_time)
        self.last_call_time = time.time()
    
    def _handle_rate_limit_error(self, error: Exception):
        """Handle rate limit errors by increasing delay."""
        error_msg = str(error)
        if "Ratelimit" in error_msg or "rate" in error_msg.lower():
            print("WARNING: Rate limit encountered. Will wait longer before next search.")
            self.delay_seconds = min(self.delay_seconds * 2, 30.0)
    
    def duckduckgo_search(self, query: str, max_results: Optional[int] = None) -> str:
        """
        Search DuckDuckGo with automatic rate limiting delays.
        
        Args:
            query: The search query string
            max_results: Maximum number of results (defaults to fixed_max_results if not provided)
            
        Returns:
            JSON string of search results
        """
        self._apply_rate_limit()
        try:
            return super().duckduckgo_search(query, max_results)
        except Exception as e:
            self._handle_rate_limit_error(e)
            raise
    
    def duckduckgo_news(self, query: str, max_results: Optional[int] = None) -> str:
        """
        Search DuckDuckGo News with automatic rate limiting delays.
        
        Args:
            query: The search query string
            max_results: Maximum number of results (defaults to fixed_max_results if not provided)
            
        Returns:
            JSON string of news results
        """
        self._apply_rate_limit()
        try:
            return super().duckduckgo_news(query, max_results)
        except Exception as e:
            self._handle_rate_limit_error(e)
            raise


def get_user_topic() -> Tuple[str, str]:
    """
    Get research topic from user via CLI arguments or interactive input.
    
    Returns:
        Tuple of (topic, output_filename)
    """
    parser = argparse.ArgumentParser(
        description='Generate comprehensive IEEE-formatted research reports on any topic',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python research_assistant.py --topic "AI in Healthcare"
  python research_assistant.py --topic "Climate Change Impact" --output climate_report
  python research_assistant.py --interactive
  python research_assistant.py -t "Blockchain Technology" -o blockchain_report
        """
    )
    
    parser.add_argument(
        '-t', '--topic',
        type=str,
        help='Research topic for the report (e.g., "AI in Healthcare")'
    )
    
    parser.add_argument(
        '-o', '--output',
        type=str,
        default='report',
        help='Output filename without extension (default: report). Files will be saved as <output>.md and <output>.pdf'
    )
    
    parser.add_argument(
        '-i', '--interactive',
        action='store_true',
        help='Interactive mode: prompt for topic input'
    )
    
    args = parser.parse_args()
    
    # Get topic
    topic = args.topic
    
    # If interactive mode is explicitly requested, always prompt (even if topic provided)
    # Otherwise, only prompt if no topic was provided
    if args.interactive or not topic:
        # Interactive input mode
        print("\n" + "="*60)
        print("Research Paper Generator")
        print("="*60)
        print("\nEnter your research topic:")
        print("(You can enter multiple lines. Press Enter twice to finish, or Ctrl+Z then Enter on Windows)\n")
        lines = []
        while True:
            try:
                line = input()
                if not line.strip() and lines:  # Empty line after content
                    break
                if line.strip():
                    lines.append(line.strip())
            except EOFError:
                break
            except KeyboardInterrupt:
                print("\n\n[CANCELLED] Exiting...")
                sys.exit(0)
        interactive_topic = ' '.join(lines) if lines else None
        # Use interactive topic if provided, otherwise keep command-line topic
        if interactive_topic:
            topic = interactive_topic
        elif args.interactive and not interactive_topic:
            # If interactive mode was explicitly requested but user didn't provide topic
            print("\n[WARNING] No topic entered in interactive mode.")
            topic = None
    
    if not topic or not topic.strip():
        parser.print_help()
        print("\nERROR: No topic provided.")
        print("Use --topic 'Your Topic' or --interactive to provide a topic.")
        sys.exit(1)
    
    return topic.strip(), args.output


def setup_assistant_and_tools():
    """Initialize and configure the assistant with all required tools."""
    print("Starting Research Assistant...")
    
    # Set up search tools - prefer Tavily if available, otherwise use DuckDuckGo
    search_tools = []
    local_use_tavily = use_tavily  # Use local variable to avoid modifying global
    
    if local_use_tavily:
        print("Using Tavily Search API (better rate limits and comprehensive results)")
        try:
            tavily_tool = TavilySearch(api_key=tavily_key, max_results=20)  # Maximum results for comprehensive research
            search_tools.append(tavily_tool)
            print("Tavily Search initialized successfully (advanced depth, 20 results per query)")
        except Exception as e:
            print(f"Warning: Could not initialize Tavily: {e}")
            print("Falling back to DuckDuckGo")
            local_use_tavily = False
    
    if not local_use_tavily:
        print("Using rate-limited DuckDuckGo search (with 3-second delays)")
        search_tools.append(RateLimitedDuckDuckGo(fixed_max_results=5, delay_seconds=3.0))
        if not tavily_key:
            print("\nTIP: For better results, add TAVILY_API_KEY to your .env file")
            print("Get a free API key at: https://tavily.com")
    
    print()
    
    # Initialize PDF generator tool
    pdf_generator = PDFGeneratorTool()
    
    # Use a better model for long-form content generation
    # Fallback models list: ordered by preference
    fallback_models = [
        "llama-3.3-70b-versatile",  # Primary (best quality)
        "qwen/qwen3-32b",        # Fallback 1 (good quality, large context)
        "openai/gpt-oss-120b",   # Fallback 2 (if available)
        "llama-3.1-8b-instant",      # Fallback 3 (faster, smaller)
    ]
    
    # Get model from env or use default
    preferred_model = os.getenv("GROQ_MODEL", "").strip()
    if preferred_model:
        # If user specified a model, try it first
        model_list = [preferred_model] + [m for m in fallback_models if m != preferred_model]
    else:
        model_list = fallback_models
    
    llm_model = model_list[0]
    
    print(f"Using LLM model: {llm_model}")
    if llm_model == "llama-3.3-70b-versatile":
        print("✓ Using recommended model for comprehensive reports")
    else:
        print("Note: For comprehensive reports, llama-3.3-70b-versatile is recommended")
    if len(model_list) > 1:
        print(f"Fallback models available: {', '.join(model_list[1:])}")
    print("Set GROQ_MODEL in .env to change the model\n")
    
    tools_list = search_tools + [FileTools(), pdf_generator]
    
    assistant = Assistant(
        llm=Groq(model=llm_model),
        description=description,
        instructions=[instructions],
        # Use Tavily as primary, DuckDuckGo as fallback, plus FileTools and PDF generator
        tools=tools_list,
        show_tool_calls=True,
        # Continue processing even if some tools fail
        markdown=True,
    )
    
    return assistant, pdf_generator, model_list, tools_list


def sanitize_filename(filename: str) -> str:
    """Sanitize filename to remove invalid characters."""
    # Remove invalid filename characters
    filename = re.sub(r'[<>:"/\\|?*]', '', filename)
    # Remove leading/trailing spaces and dots
    filename = filename.strip(' .')
    # Ensure it's not empty
    if not filename:
        filename = "report"
    return filename


def read_file_with_fallback(file_path: str) -> str:
    """
    Read a file with encoding fallback to handle various encodings.
    
    Args:
        file_path: Path to the file to read
        
    Returns:
        File contents as string
        
    Raises:
        IOError: If file cannot be read with any encoding
    """
    encodings = ['utf-8', 'utf-8-sig', 'latin-1', 'cp1252', 'iso-8859-1']
    
    # Try each encoding
    for encoding in encodings:
        try:
            with open(file_path, 'r', encoding=encoding) as f:
                return f.read()
        except UnicodeDecodeError:
            continue
        except Exception as e:
            # If it's not an encoding error, try with errors='replace'
            if encoding == encodings[0]:  # Try utf-8 with error handling first
                try:
                    with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                        content = f.read()
                        print(f"[WARNING] File contained invalid UTF-8 characters, replaced with '?'")
                        return content
                except Exception:
                    pass
    
    # Last resort: read as binary and decode with error handling
    try:
        with open(file_path, 'rb') as f:
            content = f.read().decode('utf-8', errors='replace')
            print(f"[WARNING] File read with encoding errors, some characters may be replaced")
            return content
    except Exception as e:
        raise IOError(f"Could not read file {file_path} with any encoding: {e}")


def main():
    """Main function to run the research assistant."""
    # Get topic and output filename from user
    topic, output_filename = get_user_topic()
    
    # Sanitize output filename
    output_filename = sanitize_filename(output_filename)
    
    print(f"\n[INFO] Research Topic: {topic}")
    print(f"[INFO] Output files: {output_filename}.md, {output_filename}.pdf\n")
    
    # Generate dynamic query
    query = generate_research_query(topic, output_filename)
    
    # Setup assistant and tools
    assistant, pdf_generator, fallback_models, tools_list = setup_assistant_and_tools()
    
    # File paths
    report_md_path = os.path.join(os.getcwd(), f"{output_filename}.md")
    report_pdf_path = os.path.join(os.getcwd(), f"{output_filename}.pdf")
    
    try:
        # Run the assistant and capture the full response
        print("\n[INFO] Generating research report...")
        full_response_content = None
        
        # Try to run with current model, fallback to alternatives if rate limited
        current_model_index = 0
        max_retries = len(fallback_models)
        
        while current_model_index < max_retries:
            try:
                # Use print_response to display progress and tool calls
                assistant.print_response(query, markdown=True)
                break  # Success, exit retry loop
                
            except TypeError as te:
                # Handle cases where response might be None
                if "'NoneType' object is not subscriptable" in str(te) or "NoneType" in str(te):
                    print("\n[INFO] Assistant completed (handling response...)")
                    break
                else:
                    raise
                    
            except Exception as e:
                error_msg = str(e)
                
                # Check if it's a rate limit error
                is_rate_limit = (
                    "429" in error_msg or
                    "rate limit" in error_msg.lower() or
                    "rate_limit" in error_msg.lower() or
                    "tokens per day" in error_msg.lower() or
                    "TPD" in error_msg
                )
                
                if is_rate_limit and current_model_index < len(fallback_models) - 1:
                    # Try next fallback model
                    current_model_index += 1
                    next_model = fallback_models[current_model_index]
                    print(f"\n[WARNING] Rate limit reached for current model.")
                    print(f"[INFO] Automatically switching to fallback model: {next_model}")
                    
                    # Recreate assistant with fallback model
                    assistant = Assistant(
                        llm=Groq(model=next_model),
                        description=description,
                        instructions=[instructions],
                        tools=tools_list,  # Reuse same tools
                        show_tool_calls=True,
                        markdown=True,
                    )
                    print(f"[INFO] Retrying with {next_model}...\n")
                    continue
                else:
                    # Not a rate limit error, or no more fallbacks available
                    print(f"[WARNING] Error during assistant execution: {e}")
                    if is_rate_limit:
                        print(f"\n[ERROR] Rate limit reached for all available models.")
                        print("[SOLUTION] Options:")
                        print("  1. Wait ~1 hour for rate limit to reset")
                        print("  2. Upgrade to Groq Dev Tier at: https://console.groq.com/settings/billing")
                        print("  3. Manually set GROQ_MODEL in .env to a different model")
                        print(f"     Available models: {', '.join(fallback_models)}")
                    traceback.print_exc()
                    break
        
        # Now check if report was saved correctly
        if os.path.exists(report_md_path):
            try:
                saved_content = read_file_with_fallback(report_md_path)
            except Exception as read_error:
                print(f"[WARNING] Could not read report file: {read_error}")
                saved_content = ""
            
            # If file is too small (likely only title saved), try to get full content
            if len(saved_content) < 500:
                print("\n[WARNING] Report file seems incomplete. Re-running assistant to capture full content...")
                try:
                    # Run assistant again to get full response content
                    run_response = assistant.run(query, stream=False)
                    
                    # Extract content from response
                    if run_response:
                        if hasattr(run_response, 'content'):
                            full_response_content = str(run_response.content)
                        elif hasattr(run_response, 'messages'):
                            # Get the last assistant message
                            for msg in reversed(run_response.messages):
                                if hasattr(msg, 'content'):
                                    full_response_content = str(msg.content)
                                    break
                                elif hasattr(msg, 'text'):
                                    full_response_content = str(msg.text)
                                    break
                        elif isinstance(run_response, str):
                            full_response_content = run_response
                        elif isinstance(run_response, dict):
                            full_response_content = run_response.get("content", "") or run_response.get("response", "") or str(run_response)
                        
                        # Clean up content if needed
                        if full_response_content:
                            # Remove markdown code blocks if present
                            if "```markdown" in full_response_content:
                                start = full_response_content.find("```markdown") + 11
                                end = full_response_content.find("```", start)
                                if end > start:
                                    full_response_content = full_response_content[start:end].strip()
                            elif full_response_content.count("```") >= 2:
                                parts = full_response_content.split("```")
                                if len(parts) >= 3:
                                    extracted = parts[1].strip()
                                    if extracted.startswith("markdown"):
                                        extracted = extracted[8:].strip()
                                    if len(extracted) > len(full_response_content) * 0.5:
                                        full_response_content = extracted
                            
                            # Save the extracted content
                            if len(full_response_content) > 500:
                                try:
                                    with open(report_md_path, 'w', encoding='utf-8') as f:
                                        f.write(full_response_content)
                                    print(f"[SUCCESS] Saved complete report to {output_filename}.md ({len(full_response_content)} characters)")
                                except Exception as save_error:
                                    print(f"[WARNING] Could not save extracted content: {save_error}")
                except Exception as extract_error:
                    print(f"[WARNING] Could not extract full content: {extract_error}")
        
        print("\n[SUCCESS] Research complete!")
        
        # Wait a moment for file operations to complete
        time.sleep(2)  # Increased wait time for file operations
        
        # Try to find the markdown file (check multiple possible locations)
        found_md_file = None
        possible_paths = [
            report_md_path,  # Expected absolute path
            f"{output_filename}.md",  # Relative filename
        ]
        
        for path in possible_paths:
            if os.path.exists(path):
                file_size = os.path.getsize(path)
                if file_size > 100:  # Only use if file has meaningful content
                    found_md_file = path
                    print(f"\n[INFO] Found markdown file: {path} ({file_size} bytes)")
                    break
        
        # Automatically convert markdown to PDF if it exists
        if found_md_file:
            print(f"\n[INFO] Converting {found_md_file} to PDF...")
            try:
                # Ensure we use absolute path for PDF output
                pdf_output_path = os.path.abspath(report_pdf_path)
                
                result = pdf_generator.generate_pdf_from_markdown_file(found_md_file, pdf_output_path)
                print(f"[INFO] {result}")
                
                # Check if PDF was actually created
                if os.path.exists(pdf_output_path):
                    pdf_size = os.path.getsize(pdf_output_path)
                    print(f"[SUCCESS] PDF file created successfully!")
                    print(f"[INFO] PDF file: {pdf_output_path}")
                    print(f"[INFO] PDF file size: {pdf_size} bytes")
                else:
                    # Try to find PDF in current directory
                    pdf_filename = os.path.basename(pdf_output_path)
                    if os.path.exists(pdf_filename):
                        pdf_size = os.path.getsize(pdf_filename)
                        print(f"[SUCCESS] PDF file created successfully!")
                        print(f"[INFO] PDF file: {os.path.abspath(pdf_filename)}")
                        print(f"[INFO] PDF file size: {pdf_size} bytes")
                    else:
                        print(f"[WARNING] PDF generation reported success but file not found at expected location")
                        print(f"[INFO] Expected location: {pdf_output_path}")
                        # List PDF files in current directory
                        pdf_files = [f for f in os.listdir(".") if f.endswith(".pdf")]
                        if pdf_files:
                            print(f"[INFO] Found PDF files in current directory: {pdf_files}")
            except Exception as pdf_error:
                print(f"[ERROR] Could not generate PDF: {pdf_error}")
                traceback.print_exc()
                print(f"\n[INFO] Troubleshooting:")
                print(f"  - Markdown file location: {found_md_file}")
                print(f"  - Expected PDF location: {report_pdf_path}")
                print(f"  - You can manually convert the markdown file if needed")
        else:
            print(f"\n[INFO] Markdown file not found. PDF generation skipped.")
            print(f"[INFO] Searched in:")
            for path in possible_paths:
                exists = "EXISTS" if os.path.exists(path) else "not found"
                print(f"  - {path} ({exists})")
            
            # Check for any .md files in current directory
            md_files = [f for f in os.listdir(".") if f.endswith(".md")]
            if md_files:
                print(f"[INFO] Found markdown files in current directory: {md_files}")
                print(f"[INFO] You can manually convert these to PDF if needed")
            
    except KeyboardInterrupt:
        print("\n[WARNING] Process interrupted by user.")
    except Exception as e:
        print(f"\n[ERROR] An error occurred: {e}")
        traceback.print_exc()
        print("Please check the generated report if available.")


if __name__ == "__main__":
    main()
