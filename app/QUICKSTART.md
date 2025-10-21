# Quick Start Guide

## 🚀 Running the Application

The application is **ready to use**! Follow these simple steps:

### 1. Start the Streamlit App

```bash
cd app
uv run streamlit run app.py
```

Or if you're using pip:

```bash
streamlit run app.py
```

### 2. Use the Interface

Once the app opens in your browser:

#### Setup (in the sidebar):

1. **Enter a documentation URL**
   - Example: `https://docs.firecrawl.dev`
   - Example: `https://docs.anthropic.com`
   - Example: `https://python.langchain.com/docs/`

2. **Click "🔍 Discover URLs"**
   - The app will find all pages on the site
   - This takes 2-5 seconds

3. **Select how many pages to crawl**
   - Use the slider to choose (recommended: 10-20 for testing)
   - More pages = better coverage but longer processing time

4. **Click "🚀 Crawl & Index"**
   - The app will:
     - Crawl the selected pages
     - Chunk the content
     - Create embeddings
     - Build the vector store
     - Initialize the agent
   - This takes 30-60 seconds depending on the number of pages

5. **Wait for "✅ Ready to chat!" status**

#### Chat (in the main area):

Once setup is complete, start asking questions!

**Example questions:**
- "What is [technology name]?"
- "How do I authenticate?"
- "What are the main features?"
- "Show me an example of [feature]"

The agent will:
- Search the documentation
- Find relevant sections
- Provide accurate answers with source citations

## 📝 Example Workflow

```
User: Enter URL → https://docs.firecrawl.dev
User: Click "Discover URLs" → Found 50 URLs
User: Select 15 pages
User: Click "Crawl & Index" → Processing...
✅ Ready to chat!

User: "What is Firecrawl?"
Agent: "Firecrawl is a web scraping tool... [Source: Getting Started]"

User: "How do I use the crawl endpoint?"
Agent: "To use the crawl endpoint... [Source: API Reference]"
```

## ⚙️ Configuration

All API keys are already configured in the `.env` file.

If you need to change them:

1. Edit `.env`
2. Update the keys
3. Restart the Streamlit app

## 🐛 Troubleshooting

**"FIRECRAWL_API_KEY not found"**
- Make sure `.env` file exists in the app directory
- Check that the keys are properly formatted

**"No documents were crawled"**
- Try a different URL
- Check internet connection
- Verify the documentation site is accessible

**Slow crawling**
- Reduce the number of pages
- Some sites may have rate limiting

**Agent not responding**
- Check that crawling completed successfully
- Look for the "✅ Ready to chat!" status
- Restart the app if needed

## 💡 Tips

- **Start small**: Test with 10-15 pages first
- **Check status**: Wait for "Ready to chat!" before asking questions
- **Be specific**: Ask clear, focused questions
- **Use sources**: The agent provides URLs - click them to verify
- **Fresh start**: Refresh the page to index a new documentation site

## 📊 What's Happening Behind the Scenes

1. **URL Discovery**: Firecrawl's `/map` endpoint finds all pages
2. **Crawling**: Firecrawl's `batch_scrape` extracts clean markdown
3. **Chunking**: Content split into 1000-char chunks with 100-char overlap
4. **Embedding**: OpenAI's `text-embedding-3-small` creates vectors
5. **Storage**: Chroma stores embeddings in memory
6. **Agent**: LangGraph ReAct agent with search tool
7. **Chat**: Streamlit provides the conversational interface

## 🎯 Next Steps

After getting comfortable with the basic app:

1. Try different documentation sites
2. Experiment with different numbers of pages
3. Ask complex, multi-part questions
4. Check the "Scaling Tips" in the sidebar for production guidance

---

**Ready?** Run `uv run streamlit run app.py` and start exploring! 🚀
