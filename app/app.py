"""
Streamlit app for converting documentation sites into chatbots using LangGraph.
"""
import os
import streamlit as st
from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, AIMessage

# Load environment variables
load_dotenv()

# Import our modules
from src.crawler import DocumentationCrawler
from src.vectorstore import VectorStoreManager
from src.tools import create_search_tool
from src.agent import create_documentation_agent


# Page configuration
st.set_page_config(
    page_title="Docs to Agent",
    page_icon="📚",
    layout="wide"
)


def initialize_session_state():
    """Initialize all session state variables."""
    if 'discovered_urls' not in st.session_state:
        st.session_state.discovered_urls = []
    if 'vectorstore' not in st.session_state:
        st.session_state.vectorstore = None
    if 'agent' not in st.session_state:
        st.session_state.agent = None
    if 'messages' not in st.session_state:
        st.session_state.messages = []
    if 'crawl_status' not in st.session_state:
        st.session_state.crawl_status = 'not_started'


def discover_urls(base_url: str):
    """Discover URLs from the documentation site."""
    try:
        with st.spinner("🔍 Discovering URLs..."):
            crawler = DocumentationCrawler()
            urls = crawler.discover_urls(base_url, limit=100)
            st.session_state.discovered_urls = urls
            st.success(f"✅ Found {len(urls)} URLs")
    except Exception as e:
        st.error(f"❌ Error discovering URLs: {str(e)}")


def crawl_and_index(urls: list, max_pages: int):
    """Crawl documentation and create vector store."""
    try:
        # Step 1: Crawl
        with st.spinner(f"📄 Crawling {min(len(urls), max_pages)} pages..."):
            crawler = DocumentationCrawler()
            documents = crawler.crawl_documentation(urls, max_pages=max_pages)

        if not documents:
            st.error("No documents were crawled. Please check the URLs and try again.")
            return

        # Step 2: Chunk and create vector store
        with st.spinner("✂️ Chunking documents..."):
            vs_manager = VectorStoreManager()
            chunks = vs_manager.chunk_documents(documents)

        with st.spinner("🔢 Creating vector store..."):
            vectorstore = vs_manager.create_vectorstore(chunks)
            st.session_state.vectorstore = vectorstore

        # Step 3: Create agent
        with st.spinner("🤖 Creating agent..."):
            search_tool = create_search_tool(vectorstore)
            agent = create_documentation_agent([search_tool])
            st.session_state.agent = agent

        st.session_state.crawl_status = 'completed'
        st.success("✅ Documentation indexed! You can now chat with it below.")

    except Exception as e:
        st.error(f"❌ Error: {str(e)}")
        st.session_state.crawl_status = 'error'


def render_sidebar():
    """Render the sidebar with setup controls."""
    with st.sidebar:
        st.title("⚙️ Setup")

        # URL input
        base_url = st.text_input(
            "Documentation URL",
            placeholder="https://docs.example.com",
            help="Enter the base URL of the documentation site you want to convert into an agent"
        )

        # Discover URLs button
        if st.button("🔍 Discover URLs", disabled=not base_url, use_container_width=True):
            discover_urls(base_url)

        # Show discovered URLs count
        if st.session_state.discovered_urls:
            st.info(f"📊 Discovered {len(st.session_state.discovered_urls)} URLs")

            # Max pages slider
            max_pages = st.slider(
                "Pages to crawl",
                min_value=5,
                max_value=min(50, len(st.session_state.discovered_urls)),
                value=min(20, len(st.session_state.discovered_urls)),
                help="Select how many pages to crawl (recommended: 10-30 for testing)"
            )

            # Crawl button
            if st.button("🚀 Crawl & Index", use_container_width=True):
                crawl_and_index(st.session_state.discovered_urls, max_pages)

        # Status indicator
        st.divider()
        st.subheader("📊 Status")

        if st.session_state.crawl_status == 'not_started':
            st.info("Ready to start")
        elif st.session_state.crawl_status == 'completed':
            st.success("✅ Ready to chat!")
        elif st.session_state.crawl_status == 'error':
            st.error("❌ Error occurred")

        # Scaling tips
        with st.expander("💡 Scaling Tips"):
            st.markdown("""
            **For larger documentation sites:**

            1. **Increase crawl limit**: Modify the code to crawl more pages
            2. **Use async crawling**: Implement async for faster processing
            3. **Add persistence**: Save vector store to disk with Chroma's persist feature
            4. **Filter URLs**: Use Firecrawl's search parameter to target specific sections
            5. **Batch processing**: Split large crawls into batches
            6. **Production DB**: Replace Chroma with Pinecone or Weaviate for scale

            **For production:**
            - Add error handling and retry logic
            - Implement rate limiting
            - Use Redis for caching
            - Add authentication
            - Monitor API usage
            """)


def render_chat():
    """Render the chat interface."""
    st.title("💬 Chat with Documentation")

    # Check if agent is ready
    if st.session_state.agent is None:
        st.info("👈 Please set up your documentation in the sidebar first!")
        st.markdown("""
        ### How to use:
        1. Enter a documentation URL in the sidebar (e.g., `https://docs.firecrawl.dev`)
        2. Click "Discover URLs" to find all pages
        3. Select how many pages to crawl (start with 10-20)
        4. Click "Crawl & Index" and wait for processing
        5. Start chatting!
        """)
        return

    # Display chat messages
    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    # Chat input
    if prompt := st.chat_input("Ask a question about the documentation..."):
        # Add user message
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        # Get agent response
        with st.chat_message("assistant"):
            # Create status and message placeholders
            status_placeholder = st.empty()
            message_placeholder = st.empty()

            try:
                # Create config with thread ID for conversation memory
                config = {"configurable": {"thread_id": "documentation_chat"}}

                # Generator function for real-time streaming
                def generate_response():
                    """Generator that yields tokens from LangGraph stream."""
                    status_placeholder.markdown("🤔 **Thinking...**")
                    first_content_token = True
                    tool_call_detected = False
                    final_answer_started = False

                    # Stream with "messages" mode for real LLM tokens
                    for msg, metadata in st.session_state.agent.stream(
                        {"messages": [HumanMessage(content=prompt)]},
                        config=config,
                        stream_mode="messages"
                    ):
                        # Check which node is streaming
                        langgraph_node = metadata.get("langgraph_node", "")

                        # Skip tool outputs entirely (they contain the search results, not answer tokens)
                        if "tools" in langgraph_node.lower() or "tool" in langgraph_node.lower():
                            if not tool_call_detected:
                                status_placeholder.markdown("🔍 **Searching documentation...**")
                                tool_call_detected = True
                            continue  # Skip all tool messages

                        # Only stream content from the "agent" node (the LLM's response)
                        if "agent" in langgraph_node.lower() and hasattr(msg, 'content'):
                            content = msg.content

                            # Only yield non-empty content tokens
                            if content:
                                # Update status on first content token
                                if first_content_token:
                                    status_placeholder.markdown("💬 **Generating answer...**")
                                    first_content_token = False
                                    final_answer_started = True

                                # Yield the token only if we're in final answer mode
                                if final_answer_started:
                                    yield content

                    # Clear status when streaming is complete
                    status_placeholder.empty()

                # Use st.write_stream for automatic token-by-token display
                with message_placeholder.container():
                    full_response = st.write_stream(generate_response())

            except Exception as e:
                error_msg = f"❌ Error: {str(e)}"
                status_placeholder.empty()
                message_placeholder.markdown(error_msg)
                full_response = error_msg

        # Add assistant response to history
        st.session_state.messages.append({"role": "assistant", "content": full_response})


def main():
    """Main application function."""
    initialize_session_state()
    render_sidebar()
    render_chat()


if __name__ == "__main__":
    main()
