from typing import Dict, List

from rag.search_service import semantic_search


def search_documents(
        query: str,
        filters: Dict = None,
        top_k: int = 5
):
    """
    Search the knowledge base.

    Args:
        query: Natural language query
        filters: Optional metadata filters
        top_k: Number of documents

    Returns:
        Matching document chunks
    """

    results = semantic_search(
        query=query,
        filters=filters,
        top_k=top_k
    )

    return results