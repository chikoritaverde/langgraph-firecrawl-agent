"""
Firecrawl integration for discovering and crawling documentation sites.
"""
import os
from typing import List, Dict
from firecrawl import FirecrawlApp
from langchain_core.documents import Document


class DocumentationCrawler:
    """Handles all Firecrawl interactions for documentation crawling."""

    def __init__(self):
        """Initialize the Firecrawl client."""
        api_key = os.getenv("FIRECRAWL_API_KEY")
        if not api_key:
            raise ValueError("FIRECRAWL_API_KEY not found in environment variables")
        self.app = FirecrawlApp(api_key=api_key)

    def discover_urls(self, base_url: str, limit: int = 100) -> List[str]:
        """
        Discover all URLs on a documentation site using the /map endpoint.

        Args:
            base_url: The base URL of the documentation site
            limit: Maximum number of URLs to discover

        Returns:
            List of discovered URLs
        """
        print(f"🔍 Discovering URLs from {base_url}...")

        try:
            response = self.app.map(base_url, limit=limit)

            # Extract URLs from response
            if hasattr(response, 'links'):
                urls = []
                for link in response.links:
                    if isinstance(link, str):
                        urls.append(link)
                    elif hasattr(link, 'url'):
                        urls.append(link.url)
                    else:
                        urls.append(link.get('url'))
            else:
                urls = response.get('links', [])

            print(f"✅ Found {len(urls)} URLs")
            return urls

        except Exception as e:
            print(f"❌ Error discovering URLs: {str(e)}")
            raise

    def crawl_documentation(self, urls: List[str], max_pages: int = 50) -> List[Document]:
        """
        Crawl the provided URLs and return LangChain Document objects.

        Args:
            urls: List of URLs to crawl
            max_pages: Maximum number of pages to crawl

        Returns:
            List of LangChain Document objects
        """
        # Limit the number of URLs to crawl
        urls_to_crawl = urls[:max_pages]
        print(f"📄 Crawling {len(urls_to_crawl)} pages...")

        documents = []

        try:
            # Use batch scrape for efficiency
            result = self.app.batch_scrape(
                urls_to_crawl,
                formats=['markdown']
            )

            # Convert to LangChain documents
            if hasattr(result, 'data'):
                scraped_data = result.data
            else:
                scraped_data = result.get('data', [])

            for item in scraped_data:
                # Extract content and metadata
                if hasattr(item, 'markdown'):
                    content = item.markdown
                    # Get metadata
                    if hasattr(item, 'metadata'):
                        meta = item.metadata
                        url = meta.url if hasattr(meta, 'url') else meta.get('url', '')
                        title = meta.title if hasattr(meta, 'title') else meta.get('title', '')
                    else:
                        url = ''
                        title = ''

                    metadata = {'url': url, 'title': title}
                else:
                    content = item.get('markdown', '')
                    metadata = {
                        'url': item.get('metadata', {}).get('url', ''),
                        'title': item.get('metadata', {}).get('title', '')
                    }

                if content:
                    doc = Document(
                        page_content=content,
                        metadata=metadata
                    )
                    documents.append(doc)

            print(f"✅ Successfully crawled {len(documents)} pages")
            return documents

        except Exception as e:
            print(f"❌ Error crawling documentation: {str(e)}")
            raise
