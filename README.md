### Artemis

### 1. Clone the Repository

Start by cloning this repository to your local machine:
```bash
https://github.com/Ishant-Modi/Artemis.git
```



### 2. Set Up a Virtual Environment

To ensure that all dependencies are managed properly, it's recommended to set up a virtual environment:

For macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

For Windows:

```bash
python -m venv venv
venv\Scripts\activate
```

### 3. Install Required Dependencies

After activating your virtual environment, install the necessary packages by running:

```bash
pip install -r requirements.txt
```

### 4. Obtain Groq Cloud API Key

To run the autonomous agent, you'll need an API key from Groq Cloud. Follow these steps to obtain one:

1. Visit the [Groq Console](https://console.groq.com/) website.
2. Sign up or log in to your account.
3. Navigate to the [API Keys](https://console.groq.com/keys) section in your account settings.
4. Click on "Create API Key".
5. Copy the generated API key.

### 5. Add API Keys to .env File

To keep your API keys secure, you'll need to add them to a .env file in the root of the project:

1. In the root directory, copy `.env.example` to `.env` (or create `.env` if it doesn't exist).
2. Replace the API key values with your actual keys.

**Required:**
```bash
GROQ_API_KEY=YOUR_API_KEY_HERE
```

**Optional (Recommended for better results):**
```bash
TAVILY_API_KEY=YOUR_TAVILY_API_KEY_HERE
```

**Getting a Tavily API Key (Optional but Recommended):**
- Tavily Search API is designed specifically for AI agents and provides:
  - Much better rate limits than DuckDuckGo
  - More comprehensive and structured search results
  - Better suited for research tasks
- Get a free API key at: [https://tavily.com](https://tavily.com)
- If you don't provide a Tavily key, the system will fall back to DuckDuckGo search

## Run the Research Assistant

The research assistant is now modular and accepts any research topic. You can run it in multiple ways:

### Basic Usage

```bash
# With command-line argument
python research_assistant.py --topic "AI in Healthcare"

# With short form
python research_assistant.py -t "Climate Change Impact"

# With custom output filename
python research_assistant.py --topic "Blockchain Technology" --output blockchain_report

# Interactive mode (prompts for topic)
python research_assistant.py --interactive
python research_assistant.py -i
```

### Command-Line Options

- `-t, --topic`: Research topic for the report (required unless using interactive mode)
- `-o, --output`: Output filename without extension (default: "report")
  - Files will be saved as `<output>.md` and `<output>.pdf`
- `-i, --interactive`: Interactive mode - prompts for topic input

### Examples

```bash
# Generate report on AI in Healthcare
python research_assistant.py --topic "AI in Healthcare"

# Generate report with custom filename
python research_assistant.py -t "Renewable Energy Trends" -o energy_report

# Interactive mode - will prompt you for the topic
python research_assistant.py --interactive
```

### Output

The assistant will:
1. Conduct extensive research on your topic (8-10 search queries)
2. Generate a comprehensive IEEE-formatted report (2000-2500 words, 4-5 pages)
3. Include 15-20 credible references with proper IEEE citations
4. Save the report as both Markdown (.md) and PDF (.pdf) files
5. Apply professional formatting with bold headings, justified paragraphs, and page numbers

### Notes

- **Search API**: The system will use Tavily Search API if `TAVILY_API_KEY` is provided (recommended for better results and rate limits). Otherwise, it falls back to DuckDuckGo with rate limiting protection.
- Web search may hit rate limits with DuckDuckGo; we've tuned the search tool to be conservative by default.
- For better results and to avoid rate limits, consider adding a Tavily API key (free tier available).
- **LLM Model**: Default is `llama-3.3-70b-versatile` for comprehensive reports. Set `GROQ_MODEL` in `.env` to change.
- Reports are automatically saved locally - no email sending configured.

## Contact & Support

If you have any questions or need support, feel free to reach out to me:

**Email:** [ishant.modi9@gmail.com](mailto:ishant.modi9@gmail.com)

