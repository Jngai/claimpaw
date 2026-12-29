"""Policy ingestion, filtered retrieval, and cited answers."""

from __future__ import annotations

from claimpaw.repositories.sample_store import SampleStore
from claimpaw.repositories.vector_index import VectorIndex
from claimpaw.schemas.common import Citation
from claimpaw.schemas.rag import PolicyAnswer, PolicyChunk, RetrievalHit
from claimpaw.security.authz import require_owner
from claimpaw.services.chunking import chunk_policy_markdown
from claimpaw.services.embeddings import cosine_similarity, embed_text, tokenize


def ingest_policies(store: SampleStore | None = None, index: VectorIndex | None = None) -> int:
    store = store or SampleStore()
    index = index or VectorIndex()
    chunks: list[PolicyChunk] = []
    seen: set[str] = set()
    for policy in store.policies:
        markdown = store.policy_texts.get(policy.source_document_id, "")
        if not markdown:
            continue
        for chunk in chunk_policy_markdown(policy, markdown):
            if chunk.chunk_id in seen:
                continue
            seen.add(chunk.chunk_id)
            chunk.embedding = embed_text(chunk.text)
            chunks.append(chunk)
    index.replace_all(chunks)
    return len(chunks)


def retrieve(
    query: str,
    *,
    owner_id: str,
    policy_id: str | None = None,
    pet_id: str | None = None,
    top_k: int = 4,
    store: SampleStore | None = None,
    index: VectorIndex | None = None,
) -> list[RetrievalHit]:
    store = store or SampleStore()
    index = index or VectorIndex()
    if not index.chunks:
        ingest_policies(store, index)

    if policy_id:
        policy = store.get_policy(policy_id, owner_id)
        pet_id = pet_id or policy.pet_id
    elif pet_id:
        store.get_pet(pet_id, owner_id)

    candidates = index.filter(owner_id=owner_id, pet_id=pet_id, policy_id=policy_id)
    query_vec = embed_text(query)
    query_tokens = set(tokenize(query))
    scored: list[RetrievalHit] = []
    for chunk in candidates:
        require_owner(chunk.owner_id, owner_id, f"chunk {chunk.chunk_id}")
        semantic = cosine_similarity(query_vec, chunk.embedding)
        chunk_tokens = set(tokenize(chunk.text))
        lexical = (
            len(query_tokens & chunk_tokens) / len(query_tokens) if query_tokens else 0.0
        )
        score = (0.55 * semantic) + (0.45 * lexical)
        scored.append(
            RetrievalHit(
                chunk_id=chunk.chunk_id,
                score=round(score, 4),
                citation=Citation(
                    document_id=chunk.document_id,
                    section=chunk.section,
                    page=chunk.page,
                    quote=chunk.text[:500],
                    source_path=chunk.source_path,
                ),
                owner_id=chunk.owner_id,
                pet_id=chunk.pet_id,
                policy_id=chunk.policy_id,
            )
        )
    scored.sort(key=lambda item: item.score, reverse=True)
    return scored[:top_k]


def answer_policy_question(
    question: str,
    *,
    owner_id: str,
    policy_id: str,
    store: SampleStore | None = None,
    index: VectorIndex | None = None,
) -> PolicyAnswer:
    store = store or SampleStore()
    policy = store.get_policy(policy_id, owner_id)
    hits = retrieve(
        question,
        owner_id=owner_id,
        policy_id=policy_id,
        pet_id=policy.pet_id,
        store=store,
        index=index,
    )
    evidence = [hit.citation for hit in hits]
    if not evidence:
        return PolicyAnswer(
            question=question,
            owner_id=owner_id,
            policy_id=policy_id,
            pet_id=policy.pet_id,
            policy_evidence=[],
            interpretation=(
                "No policy passage was retrieved for this question. "
                "ClaimPaw will not invent coverage terms."
            ),
            insufficient_evidence=True,
        )

    quotes = " ".join(item.quote for item in evidence)
    interpretation = (
        f"Based only on the retrieved passages from {policy.plan_name}, "
        f"the documents discuss: {quotes[:400]} "
        "This is a reading of the stored policy text, not a promise of reimbursement."
    )
    return PolicyAnswer(
        question=question,
        owner_id=owner_id,
        policy_id=policy_id,
        pet_id=policy.pet_id,
        policy_evidence=evidence,
        interpretation=interpretation,
        insufficient_evidence=False,
    )
