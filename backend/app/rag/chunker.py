from __future__ import annotations

from app.rag.schemas import RAGChunk

def chunk_algorithm(algorithm: dict) -> list[RAGChunk]:
    chunks = []
    algo_id = algorithm.get("id", "unknown")
    name = algorithm.get("name", "Unknown Algorithm")
    
    # Overview chunk
    overview_text = (
        f"Algorithm: {name}\n"
        f"Category: {algorithm.get('category', '')}\n"
        f"Description: {algorithm.get('description', '')}\n"
        f"Use when: {', '.join(algorithm.get('use_when', []))}\n"
        f"Avoid when: {', '.join(algorithm.get('avoid_when', []))}"
    )
    chunks.append(RAGChunk(
        id=f"algo_{algo_id}_overview",
        content=overview_text,
        source="algorithm_catalogue",
        metadata={"algo_id": algo_id, "type": "overview", "name": name}
    ))
    
    # Technical chunk
    tech_text = (
        f"Algorithm Technical Details for {name}:\n"
        f"Strengths: {', '.join(algorithm.get('strengths', []))}\n"
        f"Weaknesses: {', '.join(algorithm.get('weaknesses', []))}\n"
        f"Assumptions: {', '.join(algorithm.get('assumptions', []))}\n"
        f"Preprocessing hints: {algorithm.get('preprocessing_hints', '')}"
    )
    chunks.append(RAGChunk(
        id=f"algo_{algo_id}_tech",
        content=tech_text,
        source="algorithm_catalogue",
        metadata={"algo_id": algo_id, "type": "technical", "name": name}
    ))
    
    # Comparison chunk (read actual catalogue.json schema fields, with legacy fallback)
    comp_metrics = algorithm.get("comparison_metrics") or {}
    interpretability = algorithm.get("interpretability", comp_metrics.get("interpretability", ""))
    speed = algorithm.get("training_speed", comp_metrics.get("speed", ""))
    handles_categorical = algorithm.get("handles_categorical", comp_metrics.get("handles_categorical", False))
    needs_scaling = algorithm.get("needs_feature_scaling", "unknown")
    robust_outliers = algorithm.get("robust_to_outliers", "unknown")
    robust_imbalance = algorithm.get("robust_to_imbalance", "unknown")
    handles_multicollinearity = algorithm.get("handles_multicollinearity", "unknown")
    min_rows = algorithm.get("min_rows_recommended", "unknown")
    comp_text = (
        f"Algorithm Capabilities for {name}:\n"
        f"Interpretability: {interpretability}\n"
        f"Speed: {speed}\n"
        f"Handles Categorical: {handles_categorical}\n"
        f"Needs Feature Scaling: {needs_scaling}\n"
        f"Robust to Outliers: {robust_outliers}\n"
        f"Robust to Imbalance: {robust_imbalance}\n"
        f"Handles Multicollinearity: {handles_multicollinearity}\n"
        f"Min Rows Recommended: {min_rows}"
    )
    chunks.append(RAGChunk(
        id=f"algo_{algo_id}_comp",
        content=comp_text,
        source="algorithm_catalogue",
        metadata={"algo_id": algo_id, "type": "comparison", "name": name}
    ))
    
    return chunks

def chunk_archetype(archetype: dict) -> list[RAGChunk]:
    chunks = []
    arch_id = archetype.get("id", "unknown")
    name = archetype.get("name", "Unknown Archetype")
    
    content = (
        f"Dataset Archetype: {name}\n"
        f"Domain: {archetype.get('domain', '')}\n"
        f"Problem Type: {archetype.get('problem_type', '')}\n"
        f"Description: {archetype.get('description', '')}\n"
        f"Typical Features: {', '.join(archetype.get('typical_features', []))}\n"
        f"Common Challenges: {', '.join(archetype.get('common_challenges', []))}\n"
        f"Recommended Approaches: {', '.join(archetype.get('recommended_approaches', []))}\n"
        f"Preprocessing Notes: {archetype.get('preprocessing_notes', '')}\n"
        f"Evaluation Notes: {archetype.get('evaluation_notes', '')}"
    )
    
    chunks.append(RAGChunk(
        id=f"arch_{arch_id}",
        content=content,
        source="archetype_corpus",
        metadata={"arch_id": arch_id, "name": name}
    ))
    
    return chunks

def chunk_text(text: str, source: str, max_chunk_size: int = 500) -> list[RAGChunk]:
    overlap = 50
    chunks = []
    
    if not text:
        return chunks
        
    start = 0
    idx = 0
    while start < len(text):
        end = min(start + max_chunk_size, len(text))
        chunk_content = text[start:end]
        chunks.append(RAGChunk(
            id=f"{source}_chunk_{idx}",
            content=chunk_content,
            source=source,
            metadata={"index": idx}
        ))
        
        if end == len(text):
            break
            
        start += max_chunk_size - overlap
        idx += 1
        
    return chunks
