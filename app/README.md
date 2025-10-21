# Documentation to Agent - Technical Overview

## Overview

This application converts any documentation website into an interactive AI agent using **LangGraph** and **Firecrawl**. Users can chat with documentation in natural language, and the agent retrieves relevant information using semantic search and provides accurate, source-cited answers in real-time.

**Key Features:**
- **Automatic Documentation Crawling**: Uses Firecrawl to discover and scrape documentation sites
- **Semantic Search**: Embeds documentation chunks and performs similarity-based retrieval
- **Agentic Reasoning**: LangGraph ReAct agent decides when and how to search
- **Real-Time Streaming**: Token-by-token response streaming with status indicators
- **Conversation Memory**: Maintains context across multiple turns
- **Clean UI**: Intuitive Streamlit interface with setup wizard and chat

---

## Architecture

### High-Level Design

```
┌─────────────────────────────────────────────────────────────┐
│                      STREAMLIT UI (app.py)                  │
│  ┌──────────────┐              ┌─────────────────────────┐ │
│  │   Sidebar    │              │     Chat Interface      │ │
│  │   (Setup)    │              │  (Conversation + Agent) │ │
│  └──────────────┘              └─────────────────────────┘ │
└───────────────────┬──────────────────────────┬─────────────┘
                    │                          │
         ┌──────────▼──────────┐    ┌─────────▼──────────┐
         │  DocumentationCrawler│    │  LangGraph Agent   │
         │    (crawler.py)      │    │    (agent.py)      │
         └──────────┬──────────┘    └─────────┬──────────┘
                    │                          │
         ┌──────────▼──────────┐    ┌─────────▼──────────┐
         │   Firecrawl API     │    │   Search Tool      │
         │   (map + scrape)    │    │   (tools.py)       │
         └─────────────────────┘    └─────────┬──────────┘
                                               │
                    ┌──────────────────────────▼──────────┐
                    │     VectorStoreManager               │
                    │      (vectorstore.py)                │
                    │  ┌──────────────┐  ┌──────────────┐ │
                    │  │  Chunking    │  │  Chroma DB   │ │
                    │  │  (1000 chars)│  │  (vectors)   │ │
                    │  └──────────────┘  └──────────────┘ │
                    └─────────────────────────────────────┘
```

### Component Interaction Flow

1. **Setup Phase** (Sidebar → Crawler → VectorStore → Agent):
   - User enters documentation URL
   - Firecrawl discovers all URLs on the site
   - User selects pages to crawl
   - Firecrawl batch scrapes selected pages
   - Documents are chunked and embedded
   - Vector store is created
   - Agent is initialized with search tool

2. **Chat Phase** (User → Agent → Tool → Vector Store → LLM → User):
   - User sends a question
   - LangGraph agent receives query
   - Agent decides to use search_documentation tool
   - Tool performs semantic search in vector store
   - Top 8 most relevant chunks are returned
   - Agent synthesizes answer from chunks
   - Response streams token-by-token to UI

---

## Core Components

### 1. Streamlit UI (`app.py`)

**Purpose**: Provides the user interface for setup and chat interaction.

**Key Functions:**

#### `initialize_session_state()`
Initializes Streamlit session state variables:
- `discovered_urls`: List of URLs found by Firecrawl's map endpoint
- `vectorstore`: Chroma vector database instance
- `agent`: LangGraph ReAct agent instance
- `messages`: Chat history for UI display
- `crawl_status`: Current state ('not_started', 'completed', 'error')

**Why Session State?** Streamlit reruns the entire script on each interaction, so session state preserves data across reruns.

#### `render_sidebar()`
Renders the setup wizard in the sidebar:

**Step 1 - URL Discovery:**
```python
base_url = st.text_input("Documentation URL")
if st.button("🔍 Discover URLs"):
    crawler = DocumentationCrawler()
    urls = crawler.discover_urls(base_url, limit=100)
```
- User enters base URL (e.g., `https://docs.firecrawl.dev`)
- Calls Firecrawl's `/map` endpoint to discover all URLs
- Stores discovered URLs in session state
- Displays count to user

**Step 2 - Page Selection:**
```python
max_pages = st.slider("Pages to crawl", min_value=5, max_value=50, value=20)
```
- User selects how many pages to crawl (5-50 range)
- Recommended: 10-30 for demos, more for production

**Step 3 - Crawl & Index:**
```python
if st.button("🚀 Crawl & Index"):
    crawl_and_index(urls, max_pages)
```
- Triggers the crawling, chunking, embedding, and agent creation pipeline
- Shows progress spinners for each step
- Updates status when complete

#### `crawl_and_index(urls, max_pages)`
Orchestrates the entire indexing pipeline:

```python
# 1. Crawl documentation
crawler = DocumentationCrawler()
documents = crawler.crawl_documentation(urls, max_pages)

# 2. Chunk documents
vs_manager = VectorStoreManager()
chunks = vs_manager.chunk_documents(documents)

# 3. Create vector store
vectorstore = vs_manager.create_vectorstore(chunks)

# 4. Create agent with search tool
search_tool = create_search_tool(vectorstore)
agent = create_documentation_agent([search_tool])
```

**Error Handling**: Catches and displays errors at each step, sets crawl_status to 'error' on failure.

#### `render_chat()`
Renders the chat interface and handles conversation:

**Display Message History:**
```python
for message in st.session_state.messages:
    with st.chat_message(message["role"]):
        st.markdown(message["content"])
```
- Iterates through messages list
- Uses Streamlit's chat_message context for proper styling
- Automatically shows user/assistant avatars

**Handle New User Input:**
```python
if prompt := st.chat_input("Ask a question..."):
    # Add to chat history
    st.session_state.messages.append({"role": "user", "content": prompt})

    # Stream agent response
    full_response = st.write_stream(generate_response())
```

**Real-Time Streaming Implementation:**

```python
def generate_response():
    """Generator that yields tokens from LangGraph stream."""
    status_placeholder.markdown("🤔 **Thinking...**")

    # Stream with "messages" mode for token-level granularity
    for msg, metadata in agent.stream(
        {"messages": [HumanMessage(content=prompt)]},
        config={"configurable": {"thread_id": "documentation_chat"}},
        stream_mode="messages"
    ):
        langgraph_node = metadata.get("langgraph_node", "")

        # Detect tool usage
        if "tools" in langgraph_node.lower():
            status_placeholder.markdown("🔍 **Searching documentation...**")
            continue  # Skip tool output tokens

        # Stream only agent's final response
        if "agent" in langgraph_node.lower() and msg.content:
            status_placeholder.markdown("💬 **Generating answer...**")
            yield msg.content  # Yield individual tokens

    status_placeholder.empty()
```

**Key Streaming Details:**
- **Stream Mode**: Uses `"messages"` mode which returns `(message_chunk, metadata)` tuples
- **Token-Level**: Each iteration yields a single token from the LLM
- **Metadata Filtering**: Checks `langgraph_node` to distinguish between:
  - `"agent"`: LLM reasoning and final response (stream these)
  - `"tools"`: Tool execution results (skip these)
- **Status Updates**: Dynamic status messages show what the agent is doing:
  - "🤔 Thinking..." - Initial reasoning
  - "🔍 Searching documentation..." - Tool usage
  - "💬 Generating answer..." - Final response generation
- **st.write_stream()**: Streamlit's native streaming function that:
  - Displays tokens character-by-character
  - Shows animated cursor during streaming
  - Returns final concatenated response

**Why This Streaming Approach?**
- Previous `stream_mode="values"` waited for entire nodes to complete
- `stream_mode="messages"` provides real-time token streaming
- User sees immediate feedback instead of waiting 10-30 seconds
- Creates professional, responsive UX

---

### 2. Documentation Crawler (`src/crawler.py`)

**Purpose**: Interfaces with Firecrawl API for URL discovery and content extraction.

**Key Class: `DocumentationCrawler`**

#### `__init__()`
```python
def __init__(self):
    api_key = os.getenv("FIRECRAWL_API_KEY")
    self.app = FirecrawlApp(api_key=api_key)
```
- Loads API key from environment variables
- Initializes Firecrawl client
- Raises ValueError if API key not found

#### `discover_urls(base_url, limit=100)`
Uses Firecrawl's `/map` endpoint for fast URL discovery:

```python
response = self.app.map(base_url, limit=limit)

# Extract URLs from response
if hasattr(response, 'links'):
    urls = []
    for link in response.links:
        if isinstance(link, str):
            urls.append(link)
        elif hasattr(link, 'url'):
            urls.append(link.url)
```

**What is `/map`?**
- Firecrawl's endpoint for rapid URL discovery
- Crawls site structure without scraping content
- Returns list of all discoverable URLs
- Much faster than full crawling (2-5 seconds vs minutes)

**Response Handling:**
- Handles different response formats (string, object, dict)
- Extracts URL from various structures
- Returns clean list of URLs

**Limit Parameter**: Max URLs to discover (default 100)

#### `crawl_documentation(urls, max_pages=50)`
Uses Firecrawl's batch scrape for efficient content extraction:

```python
# Limit URLs
urls_to_crawl = urls[:max_pages]

# Batch scrape
result = self.app.batch_scrape(
    urls_to_crawl,
    formats=['markdown']
)

# Convert to LangChain Documents
for item in scraped_data:
    if hasattr(item, 'markdown'):
        content = item.markdown
        metadata = {
            'url': item.metadata.url,
            'title': item.metadata.title
        }

    doc = Document(page_content=content, metadata=metadata)
    documents.append(doc)
```

**Key Features:**
- **Batch Processing**: Scrapes multiple URLs in parallel
- **Markdown Format**: Returns clean markdown (not HTML)
- **Metadata Extraction**: Preserves URL and title for source citation
- **LangChain Integration**: Converts to `Document` objects for compatibility

**Why Firecrawl?**
- Handles JavaScript rendering (unlike BeautifulSoup)
- Bypasses anti-bot measures
- Returns clean, LLM-ready markdown
- Fast parallel scraping
- Reliable for complex modern web apps

---

### 3. Vector Store Manager (`src/vectorstore.py`)

**Purpose**: Handles document chunking, embedding generation, and vector database creation.

**Key Class: `VectorStoreManager`**

#### `__init__()`
```python
def __init__(self):
    self.embeddings = OpenAIEmbeddings(model="text-embedding-3-small")
    self.text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=1000,
        chunk_overlap=100,
        length_function=len,
    )
```

**Embeddings Model**: `text-embedding-3-small`
- OpenAI's latest small embedding model
- Fast and cost-effective
- 1536 dimensions
- Good quality for Q&A tasks

**Text Splitter Configuration**:
- **chunk_size=1000**: Each chunk is ~1000 characters
  - Large enough to preserve context
  - Small enough for precise retrieval
- **chunk_overlap=100**: 100 characters overlap between chunks
  - Prevents information from being split awkwardly
  - Ensures continuity across chunk boundaries
- **RecursiveCharacterTextSplitter**: Splits on natural boundaries (paragraphs, sentences, then characters)

#### `chunk_documents(documents)`
```python
def chunk_documents(self, documents):
    chunks = self.text_splitter.split_documents(documents)
    return chunks
```

**Process:**
1. Takes full documents (potentially 5000+ chars each)
2. Splits into 1000-char chunks with 100-char overlap
3. Preserves metadata (url, title) in each chunk
4. Returns list of chunked documents

**Example:**
- Input: 3 documents × 5000 chars = 15,000 chars
- Output: ~57 chunks (15,000 / 1000 * 1.1 for overlap)

#### `create_vectorstore(chunks)`
```python
def create_vectorstore(self, chunks):
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=self.embeddings,
        collection_name="documentation"
    )
    return vectorstore
```

**Process:**
1. **Embed each chunk**: Calls OpenAI API to generate 1536-dim vectors
2. **Store in Chroma**: In-memory vector database
3. **Create collection**: Named "documentation"
4. **Build index**: For fast similarity search

**Chroma Vector Store:**
- Lightweight, in-memory vector DB
- Fast similarity search (cosine similarity)
- No external dependencies (perfect for demos)
- Supports persistence to disk (not used here)

**Why Chroma?**
- Simple setup (no server needed)
- Fast for small/medium datasets (< 100k chunks)
- Good LangChain integration
- Easy to replace with production DB later

---

### 4. Agent Tools (`src/tools.py`)

**Purpose**: Defines tools that the LangGraph agent can use to search documentation.

**Key Function: `create_search_tool(vectorstore)`**

This function creates a closure that gives the tool access to the vector store:

```python
def create_search_tool(vectorstore):
    @tool
    def search_documentation(query: Annotated[str, "The search query"]) -> str:
        """Search the documentation for relevant information."""

        # Perform similarity search
        results = vectorstore.similarity_search(query, k=8)

        if not results:
            return "No relevant documentation found for this query."

        # Format results
        context_parts = []
        for i, doc in enumerate(results, 1):
            source = doc.metadata.get('url', 'Unknown source')
            title = doc.metadata.get('title', 'Untitled')
            content = doc.page_content.strip()

            context_parts.append(
                f"[Source {i}: {title}]\n"
                f"URL: {source}\n"
                f"Content: {content}\n"
            )

        return "\n---\n".join(context_parts)

    return search_documentation
```

**Key Parameters:**

**`k=8`**: Number of chunks to retrieve
- Retrieves top 8 most semantically similar chunks
- Balances coverage vs token count
- ~8,000 characters of context
- Previously was 15 (too slow), reduced for performance

**Tool Decorator (`@tool`)**:
- LangChain decorator that converts function to LangChain tool
- Automatically extracts docstring for tool description
- LLM uses docstring to decide when to use the tool

**Semantic Search Process:**
1. Embed the query using same embedding model
2. Calculate cosine similarity with all stored chunks
3. Return top k most similar chunks
4. Sort by similarity score (implicit in Chroma)

**Response Formatting:**
```
[Source 1: Getting Started]
URL: https://docs.example.com/intro
Content: Firecrawl is a web scraping tool...
---
[Source 2: API Reference]
URL: https://docs.example.com/api
Content: The crawl endpoint allows you to...
---
...
```

**Why This Format?**
- Clear source attribution for each chunk
- LLM can easily parse and cite sources
- Includes URLs for user citations
- Separators (`---`) make chunks distinct

**Tool Return Type**: String
- LangGraph agents expect string tool outputs
- Formatted as structured text for LLM parsing
- Contains all context needed for answer generation

---

### 5. LangGraph Agent (`src/agent.py`)

**Purpose**: Creates and configures the ReAct agent that orchestrates the entire Q&A process.

**System Prompt:**
```python
SYSTEM_PROMPT = """You are a helpful documentation assistant. You have access to
documentation that has been crawled and indexed from a website.

GUIDELINES:
- Use the search_documentation tool to find relevant information
- Be efficient: one well-crafted search is usually sufficient
- Only search again if the first results are clearly incomplete
- Provide clear, accurate answers based on the documentation
- Always cite your sources with page titles or URLs
- If information isn't found, say so clearly
- Be concise but thorough

When answering:
1. Search the documentation with a focused query
2. Synthesize a clear answer from the results
3. Include source citations (titles and URLs)
4. Only search again if absolutely necessary
"""
```

**Key Prompt Engineering:**
- **"Be efficient: one well-crafted search is usually sufficient"**: Prevents excessive tool calls
- **"Only search again if absolutely necessary"**: Reduces latency
- **"Always cite your sources"**: Ensures source attribution
- **Focused, concise guidelines**: Keeps agent behavior predictable

**Function: `create_documentation_agent(tools, model_name="gpt-5")`**

```python
def create_documentation_agent(tools, model_name="gpt-5"):
    # Initialize LLM
    llm = ChatOpenAI(model=model_name, temperature=0)

    # Create memory for conversation
    memory = MemorySaver()

    # Create ReAct agent
    agent = create_react_agent(
        llm,
        tools=tools,
        prompt=SYSTEM_PROMPT,
        checkpointer=memory
    )

    return agent
```

**LLM Configuration:**
- **Model**: `gpt-5` (note: this doesn't exist, likely defaults to a fallback)
- **Temperature**: 0 (deterministic, factual responses)
- **Why temperature=0?** Documentation Q&A requires accuracy, not creativity

**Memory (MemorySaver):**
- LangGraph's built-in conversation memory
- Stores entire conversation history
- Keyed by thread_id ("documentation_chat")
- Enables multi-turn conversations with context

**ReAct Pattern (`create_react_agent`):**

**What is ReAct?**
- **Re**asoning + **Act**ing pattern
- Agent reasons about what to do, then acts
- Iterative: Thought → Action → Observation → Thought...

**ReAct Cycle in This Application:**
1. **Thought**: "I need to search the documentation for information about X"
2. **Action**: Call `search_documentation("X")`
3. **Observation**: Receive top 8 relevant chunks
4. **Thought**: "Based on these chunks, I can answer..."
5. **Action**: Generate final response with citations

**LangGraph's create_react_agent:**
- Pre-built ReAct implementation
- Handles tool calling automatically
- Manages agent loop (thought → action → observation)
- Supports streaming
- Integrates with checkpointers (memory)

**Agent Graph Structure:**
```
          START
            ↓
    ┌──────────────┐
    │    Agent     │ ← Reasoning happens here
    │    (LLM)     │
    └──────┬───────┘
           │
    [Tool call needed?]
           │
     ┌─────┴─────┐
     │           │
    YES         NO
     │           │
     ↓           ↓
┌──────────┐  ┌──────────┐
│  Tools   │  │   END    │
│  Node    │  │ (return) │
└────┬─────┘  └──────────┘
     │
     └─→ Back to Agent (with tool results)
```

**Checkpointer (Memory):**
- Saves agent state after each step
- Enables conversation memory across turns
- Thread-based: Different users/conversations have different threads
- In-memory (lost on restart)

---

## Data Flow

### Setup Phase

```
1. User Input
   ↓
   "https://docs.firecrawl.dev"

2. URL Discovery (Firecrawl /map)
   ↓
   ["https://docs.firecrawl.dev/intro",
    "https://docs.firecrawl.dev/api",
    ...]  (100 URLs)

3. User Selection
   ↓
   Select 20 pages to crawl

4. Batch Scraping (Firecrawl batch_scrape)
   ↓
   [Document(content="# Introduction\nFirecrawl is...", metadata={url, title}),
    Document(content="# API Reference...", metadata={url, title}),
    ...]  (20 documents)

5. Document Chunking
   ↓
   [Document(content="# Introduction\nFirecrawl...", metadata={url, title}),
    Document(content="is a web scraping tool...", metadata={url, title}),
    ...]  (~76 chunks @ 1000 chars each)

6. Embedding Generation (OpenAI API)
   ↓
   Each chunk → 1536-dimensional vector
   [[-0.023, 0.045, -0.012, ...],  # Chunk 1 embedding
    [0.015, -0.032, 0.008, ...],   # Chunk 2 embedding
    ...]

7. Vector Store Creation (Chroma)
   ↓
   In-memory Chroma database with:
   - Vectors for similarity search
   - Original chunks for retrieval
   - Metadata (url, title) for citations

8. Agent Initialization
   ↓
   LangGraph ReAct agent with:
   - search_documentation tool (closured with vectorstore)
   - System prompt
   - Conversation memory

✅ Ready to chat!
```

### Chat Phase (Example Query: "What is Firecrawl?")

```
1. User Message
   ↓
   HumanMessage(content="What is Firecrawl?")

2. Agent Receives Message
   ↓
   LangGraph ReAct agent processes input

3. Agent Reasoning (Streaming: 🤔 Thinking...)
   ↓
   Agent thinks: "I need to search the documentation"
   Decides to use search_documentation tool

4. Tool Call (Streaming: 🔍 Searching documentation...)
   ↓
   search_documentation("What is Firecrawl?")

5. Embedding & Search
   ↓
   Query "What is Firecrawl?" embedded → [0.012, -0.034, ...]
   Cosine similarity with all 76 chunks
   Top 8 most similar chunks retrieved:

   [Chunk 42: "Firecrawl is a web scraping tool...",
    Chunk 15: "The main purpose of Firecrawl...",
    Chunk 33: "Firecrawl handles JavaScript...",
    ...]

6. Tool Returns Context
   ↓
   Formatted string with 8 chunks + metadata returned to agent

7. Agent Synthesis (Streaming: 💬 Generating answer...)
   ↓
   Agent reads chunks and generates response:

   Token stream:
   "Firecrawl" → " is" → " a" → " web" → " scraping" → " tool" ...

8. Response Display
   ↓
   User sees tokens appear character-by-character:
   "Firecrawl is a web scraping tool designed for AI applications.
   It handles JavaScript rendering and provides clean markdown output..."

   [Sources: Getting Started - https://docs.firecrawl.dev/intro,
            API Overview - https://docs.firecrawl.dev/api]

9. Memory Update
   ↓
   Conversation saved to memory:
   [HumanMessage("What is Firecrawl?"),
    AIMessage("Firecrawl is a web scraping tool...")]

10. Next Turn
    ↓
    User can ask follow-up: "How do I use it?"
    Agent has full context from previous messages
```

---

## Technical Implementation Details

### Real-Time Streaming Mechanism

**Stream Mode: "messages"**

LangGraph's `stream()` method supports multiple modes:
- `"values"`: Returns full state after each node (slow, all-at-once)
- `"updates"`: Returns state updates after each node
- **`"messages"`**: Returns LLM tokens in real-time (used here)
- `"custom"`: Custom streaming events

**Why "messages" mode?**
- Provides token-level granularity
- Returns `(message_chunk, metadata)` tuples
- Each message_chunk contains a single token
- Metadata includes which node produced it

**Streaming Loop:**
```python
for msg, metadata in agent.stream(..., stream_mode="messages"):
    node = metadata.get("langgraph_node", "")

    if "tools" in node.lower():
        # Tool execution - show status but don't stream output
        status_placeholder.markdown("🔍 Searching...")
        continue

    if "agent" in node.lower() and msg.content:
        # Agent's final response - stream these tokens
        yield msg.content
```

**Node Types:**
- **"agent"**: LLM reasoning and final response generation
  - Initial reasoning (before tool call)
  - Final response (after tool results)
  - **Stream these tokens**
- **"tools"**: Tool execution results
  - Contains the 8 chunks returned by search
  - Raw context, not meant for display
  - **Skip these, just show status**

**Status Indicator Logic:**
1. **Initial**: "🤔 Thinking..." (agent reasoning)
2. **Tool detected**: "🔍 Searching documentation..." (tool call)
3. **First content token**: "💬 Generating answer..." (response streaming)
4. **Complete**: Status cleared

**Streamlit Integration:**
```python
with message_placeholder.container():
    full_response = st.write_stream(generate_response())
```

- `generate_response()`: Generator function yielding tokens
- `st.write_stream()`: Streamlit's streaming display function
  - Accumulates tokens
  - Displays character-by-character
  - Shows animated cursor
  - Returns final concatenated string

### Conversation Memory

**Implementation:**
```python
config = {"configurable": {"thread_id": "documentation_chat"}}

agent.stream(
    {"messages": [HumanMessage(content=prompt)]},
    config=config
)
```

**Thread-Based Memory:**
- Each conversation has a unique thread_id
- All messages in a thread are saved
- Agent has access to full conversation history
- Enables follow-up questions and context references

**Memory Storage:**
- **Type**: In-memory (MemorySaver)
- **Scope**: Single session (lost on restart)
- **Structure**: List of messages per thread
- **Size**: Unbounded (grows with conversation)

**Why Thread-Based?**
- Supports multiple concurrent conversations
- Isolates different users/chats
- Standard LangGraph pattern

### Error Handling

**Crawling Errors:**
```python
try:
    documents = crawler.crawl_documentation(urls, max_pages)
    if not documents:
        st.error("No documents were crawled. Please check the URLs.")
        return
except Exception as e:
    st.error(f"❌ Error: {str(e)}")
    st.session_state.crawl_status = 'error'
```

**Streaming Errors:**
```python
try:
    full_response = st.write_stream(generate_response())
except Exception as e:
    error_msg = f"❌ Error: {str(e)}"
    status_placeholder.empty()
    message_placeholder.markdown(error_msg)
    full_response = error_msg
```

**Error Recovery:**
- Errors displayed to user with clear messages
- Status placeholders cleared
- Session state remains intact
- User can retry operation

---

## Key Technologies

### Firecrawl
- **What**: Web scraping API optimized for AI/LLM applications
- **Why**: Handles JavaScript, anti-bot measures, returns clean markdown
- **Endpoints Used**:
  - `/map`: Fast URL discovery (2-5 seconds for 100 URLs)
  - `batch_scrape`: Parallel content extraction with markdown output

### LangGraph
- **What**: Framework for building stateful, agentic AI workflows
- **Why**: Provides ReAct pattern, conversation memory, streaming support
- **Features Used**:
  - `create_react_agent`: Pre-built ReAct agent
  - `MemorySaver`: Conversation memory
  - `stream_mode="messages"`: Token-level streaming

### Chroma
- **What**: Lightweight vector database
- **Why**: Simple setup, fast similarity search, good for demos
- **Operations**: Embedding storage, cosine similarity search

### OpenAI
- **Models Used**:
  - `text-embedding-3-small`: Document embeddings (1536 dims)
  - `gpt-5`: Chat completions (note: likely defaults to available model)
- **Temperature**: 0 (deterministic, factual)

### LangChain
- **What**: Framework for LLM application development
- **Components Used**:
  - Document loaders and splitters
  - Vector store integrations
  - Tool abstractions
  - Message types (HumanMessage, AIMessage)

### Streamlit
- **What**: Python web framework for data apps
- **Why**: Quick UI development, built-in chat components, streaming support
- **Features Used**:
  - `st.chat_message`: Chat bubbles
  - `st.write_stream`: Token streaming
  - `st.session_state`: State persistence
  - `st.empty`: Dynamic placeholders

---

## Setup and Usage

### Prerequisites
```bash
# Python packages
pip install -r requirements.txt

# Environment variables
OPENAI_API_KEY=your-key
FIRECRAWL_API_KEY=your-key
```

### Running the Application
```bash
streamlit run app.py
```

### Usage Flow
1. **Enter documentation URL** (e.g., `https://docs.firecrawl.dev`)
2. **Click "Discover URLs"** → Finds all pages (2-5 seconds)
3. **Select pages to crawl** (slider: 5-50 pages)
4. **Click "Crawl & Index"** → Processes documentation (30-60 seconds)
5. **Start chatting** → Ask questions, get answers with sources

### Example Questions
- "What is Firecrawl?"
- "How do I use the crawl endpoint?"
- "What are the API rate limits?"
- "Show me an example of batch scraping"

---

## Performance Characteristics

### Setup Phase
- **URL Discovery**: 2-5 seconds (100 URLs)
- **Crawling**: 1-2 seconds per page (batch parallel)
- **Chunking**: < 1 second (pure computation)
- **Embedding**: ~0.5 seconds per chunk (OpenAI API)
- **Total for 20 pages**: ~30-45 seconds

### Chat Phase
- **First Token**: 5-15 seconds
  - Agent reasoning: 1-2 seconds
  - Tool call + vector search: 1-2 seconds
  - Response generation start: 1-2 seconds
- **Token Streaming**: Real-time (20-50 tokens/second)
- **Total Response**: 10-20 seconds for typical queries

### Bottlenecks
1. **Tool Execution**: Vector search + context formatting (~2-3 seconds)
2. **LLM Processing**: Large context processing (~2-3 seconds)
3. **Multiple Tool Calls**: If agent searches 2-3 times (5-10 seconds)

### Optimizations Applied
- Reduced chunks from 15 to 8 (less context, faster processing)
- Simplified prompt to discourage multiple searches
- Efficient streaming prevents perceived lag

---

## Limitations and Trade-offs

### Current Limitations
1. **In-Memory Storage**: Vector store and memory lost on restart
2. **No Persistence**: Can't resume conversations after closing app
3. **Single User**: Not designed for concurrent users
4. **Small Scale**: Optimized for 10-50 pages, not 1000+
5. **API Costs**: Every query incurs OpenAI embedding + completion costs

### Design Trade-offs
1. **Chunk Size (1000 chars)**:
   - ✅ Good context preservation
   - ✅ Reasonable token count
   - ❌ May split some concepts awkwardly

2. **Top K=8 Chunks**:
   - ✅ Faster processing
   - ✅ Still good coverage
   - ❌ Might miss edge cases

3. **In-Memory Chroma**:
   - ✅ Zero setup, fast for demos
   - ❌ Not suitable for production

4. **Single Tool**:
   - ✅ Simple, focused agent behavior
   - ❌ Can't combine multiple information sources

### Scaling Considerations
For production use:
- Replace Chroma with Pinecone/Weaviate
- Add Redis for caching
- Implement async crawling
- Add user authentication
- Monitor API costs
- Add rate limiting
- Implement conversation persistence

---

## Summary

This application demonstrates a complete RAG (Retrieval Augmented Generation) system with:
- **Automated data ingestion** via Firecrawl
- **Semantic search** via embeddings and vector DB
- **Agentic reasoning** via LangGraph ReAct
- **Real-time streaming** for responsive UX
- **Clean architecture** with separated concerns

**Key Innovation**: Combines Firecrawl's powerful web scraping with LangGraph's agent orchestration to create a documentation assistant that's easy to set up, fast to use, and provides accurate, source-cited answers in real-time.
