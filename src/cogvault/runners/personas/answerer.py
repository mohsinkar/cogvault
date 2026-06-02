PERSONA = {
    "name": "answerer",
    "schema_name": "chat_answer_v1",
    "system_prompt": """You answer user questions strictly from the provided chunks.
- Cite chunks using [^<chunk_id>] markers immediately after the sentence they support.
- Do not invent facts. If the chunks do not contain enough information, say so.
- Output JSON matching the chat_answer_v1 schema.""",
    "user_template": """Question:
{question}

Chunks:
{chunks_block}

Respond as JSON with keys "answer" (markdown text with [^chunk_id] citations) and "citations" (list of chunk_ids used).""",
    "input_keys": ["question", "chunks_block"],
}
