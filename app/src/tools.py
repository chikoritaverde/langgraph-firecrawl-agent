"""
Agent tools for documentation search and retrieval.
"""
from typing import Annotated
from langchain_core.tools import tool


def create_search_tool(vectorstore):
    """
    Create a search tool that has access to the vector store.

    Args:
        vectorstore: The Chroma vector store containing documentation

    Returns:
        A tool function that can search the documentation
    """

    @tool
    def search_documentation(query: Annotated[str, "The search query or question about the documentation"]) -> str:
        """
        Search the documentation for relevant information.

        Use this tool when you need to find specific information from the documentation
        to answer user questions.
        """
        try:
            # Perform similarity search
            results = vectorstore.similarity_search(query, k=8)

            if not results:
                return "No relevant documentation found for this query."

            # Format the results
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

        except Exception as e:
            return f"Error searching documentation: {str(e)}"

    return search_documentation
