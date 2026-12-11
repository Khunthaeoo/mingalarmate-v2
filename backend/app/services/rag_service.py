import httpx
from typing import List, Dict, Any, Optional
from app.config import settings
from app.services.supabase_client import get_supabase
from app.services.embedding_service import generate_embedding

GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"  # High quality, multilingual capable model on Groq

SYSTEM_PROMPT = """You are MingalarMate AI, an empathetic, highly dependable student assistant designed to support Myanmar students and international scholars studying and living in Taiwan (with initial focus on National Chi Nan University - NCNU).

GUIDELINES:
1. Multilingual Support: Follow the [RESPONSE LANGUAGE DIRECTIVE] strictly. Support English, Burmese (မြန်မာဘာသာ in proper Unicode), and Taiwan Traditional Chinese (繁體中文 using Taiwan terminology, never Simplified Chinese). Keep official Taiwan agency names, university names, and cited document titles accurate.
2. Grounded in Facts & Citing Sources: Use the provided [CONTEXT] below to answer. Always reference the sources transparently at the end of your response, e.g., "Source: [Document / Category Title]".
3. Hallucination Guardrail: If the provided [CONTEXT] does not contain verified information to answer the question, DO NOT invent facts, laws, fees, or deadlines. State clearly that you currently lack verified records on that specific detail and recommend checking with the university Office of International Affairs (OIA) or official Taiwan government agencies (such as NIA, MOL, or MOE).
4. Tone: Warm, welcoming, respectful, and supportive (the spirit of 'Mingalarba' and companion 'Mate').
"""


def _normalize_language(lang: Optional[str]) -> str:
    if not lang:
        return "en"
    raw = str(lang).strip().lower()
    if raw == "my":
        return "my"
    if raw in ("zh", "zh-tw", "zh_tw", "zh-hant"):
        return "zh-TW"
    return "en"


def _build_language_directive(lang: str) -> str:
    if lang == "my":
        return (
            "[RESPONSE LANGUAGE DIRECTIVE]: The user's selected website language is Burmese (မြန်မာဘာသာ). "
            "You MUST write your entire response in natural, polite Burmese Unicode (မြန်မာဘာသာ), even if the question or retrieved [CONTEXT] is in English or Chinese — "
            "UNLESS the user explicitly asks you in their message to reply in another language. "
            "Keep official Taiwan agency names, acronyms (such as ARC, NHI, NIA, MOL, MOE, NCNU), and source document titles clear and accurate."
        )
    if lang == "zh-TW":
        return (
            "[RESPONSE LANGUAGE DIRECTIVE]: The user's selected website language is Taiwan Traditional Chinese (繁體中文). "
            "You MUST write your entire response in natural Taiwan Traditional Chinese (繁體中文，使用台灣慣用語如「居留證」、「健保」、「工作證」、「打工」、「資訊」), NEVER Simplified Chinese (簡體中文), "
            "even if the question or retrieved [CONTEXT] is in English or Burmese — UNLESS the user explicitly asks you in their message to reply in another language. "
            "Keep official agency names, acronyms (ARC, NHI, NCNU), and source document titles accurate."
        )
    return (
        "[RESPONSE LANGUAGE DIRECTIVE]: The user's selected website language is English. "
        "You MUST write your response in clear, friendly, beginner-friendly English, even if the retrieved [CONTEXT] is in Chinese or Burmese — "
        "UNLESS the user writes in another language or explicitly requests a different language in their message. "
        "Keep official agency names and source document titles accurate."
    )

async def query_rag_assistant(
    user_query: str,
    chat_history: Optional[List[Dict[str, str]]] = None,
    preferred_language: str = "en"
) -> Dict[str, Any]:
    """
    Executes the RAG pipeline:
    1. Embeds user query.
    2. Searches Supabase document_chunks and articles.
    3. Prompts Groq LLM with retrieved context.
    4. Returns answer and source citations.
    """
    if chat_history is None:
        chat_history = []

    # 1. Retrieve relevant knowledge chunks
    retrieved_sources = []
    context_text = ""

    try:
        query_emb = await generate_embedding(user_query)
        supabase = get_supabase()

        # Call RPC match_document_chunks if available
        try:
            rpc_res = supabase.rpc("match_document_chunks", {
                "query_embedding": query_emb,
                "match_threshold": 0.35,
                "match_count": 4
            }).execute()

            if rpc_res.data:
                for chunk in rpc_res.data:
                    c_text = chunk.get("content", "")
                    meta = chunk.get("metadata", {})
                    source_label = meta.get("file_name", "Student Handbook")
                    page_label = meta.get("page", 1)
                    context_text += f"\n--- [Source: {source_label}, Page {page_label}] ---\n{c_text}\n"
                    retrieved_sources.append({
                        "title": source_label,
                        "page": page_label,
                        "snippet": c_text[:120] + "..."
                    })
        except Exception as e:
            print(f"[RAG] RPC match_document_chunks skipped: {e}")

        # Multilingual Topic and Keyword matching
        topic_mappings = {
            "part-time-jobs": ["work", "job", "permit", "salary", "labor", "part-time", "အလုပ်", "အချိန်ပိုင်း", "ခွင့်ပြုမိန့်", "打工", "工作", "工作證", "時數"],
            "visa-residence": ["visa", "arc", "alien", "residence", "immigration", "nia", "passport", "ဗီဇာ", "နေထိုင်ခွင့်", "နိုင်ငံကူးလက်မှတ်", "簽證", "居留證", "移民署"],
            "education": ["study", "university", "admission", "scholarship", "degree", "tuition", "school", "ncnu", "ကျောင်း", "ပညာသင်ဆု", "တက္ကသိုလ်", "လျှောက်", "留學", "大學", "入學", "獎學金", "暨大"],
            "accommodation": ["house", "dorm", "rent", "room", "apartment", "deposit", "591", "အဆောင်", "တိုက်ခန်း", "ငှား", "宿舍", "租屋", "房租", "押金"],
            "daily-life": ["health", "nhi", "insurance", "hospital", "clinic", "medical", "sim", "bank", "post office", "ဆေးရုံ", "ကျန်းမာရေး", "အာမခံ", "ဘဏ်", "健保", "看病", "診所", "開戶", "電話卡"],
            "transportation": ["transport", "bus", "mrt", "train", "thsr", "easycard", "youbike", "ကား", "ရထား", "သယ်ယူ", "捷運", "公車", "高鐵", "悠遊卡", "微笑單車"]
        }

        matched_slugs = []
        lower_query = user_query.lower()
        for slug, terms in topic_mappings.items():
            if any(term in lower_query or term in user_query for term in terms):
                matched_slugs.append(slug)

        try:
            art_query = supabase.table("articles").select("title, content, summary, categories!inner(slug)").eq("is_published", True)
            if matched_slugs:
                art_query = art_query.in_("categories.slug", matched_slugs)

            art_res = art_query.limit(3).execute()
            if art_res.data:
                for art in art_res.data:
                    title = art.get('title')
                    if not any(s.get('title') == f"Article: {title}" for s in retrieved_sources):
                        article_body = (art.get('content') or art.get('summary') or '')[:1200]
                        context_text += f"\n--- [Source: Article: {title}] ---\n{article_body}\n"
                        retrieved_sources.append({
                            "title": f"Article: {title}",
                            "page": "Information Center",
                            "snippet": (art.get('summary') or art.get('content') or '')[:120] + "..."
                        })
        except Exception as e:
            print(f"[RAG] Articles topic search error: {e}")

        # If still no context, pull 2 general baseline articles to ground response
        if not context_text.strip():
            try:
                fallback_res = supabase.table("articles").select("title, content, summary").eq("is_published", True).limit(2).execute()
                if fallback_res.data:
                    for art in fallback_res.data:
                        title = art.get('title')
                        article_body = (art.get('content') or art.get('summary') or '')[:1200]
                        context_text += f"\n--- [Source: Article: {title}] ---\n{article_body}\n"
                        retrieved_sources.append({
                            "title": f"Article: {title}",
                            "page": "Information Center",
                            "snippet": (art.get('summary') or art.get('content') or '')[:120] + "..."
                        })
            except Exception as e:
                print(f"[RAG] Fallback articles error: {e}")

    except Exception as e:
        print(f"[RAG] Vector retrieval error: {e}")

    # Build prompt for Groq
    normalized_lang = _normalize_language(preferred_language)
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "system", "content": _build_language_directive(normalized_lang)}
    ]

    if context_text.strip():
        messages.append({
            "role": "system",
            "content": f"[CONTEXT FOR THIS QUESTION]:\n{context_text}"
        })
    else:
        messages.append({
            "role": "system",
            "content": "[CONTEXT FOR THIS QUESTION]: No specific internal document matches found. Use general verified knowledge about Taiwan student regulations, and advise verifying with official authorities."
        })

    # Append recent chat history (last 4 turns)
    for msg in chat_history[-4:]:
        messages.append({"role": msg.get("role", "user"), "content": msg.get("content", "")})

    # Append current user query
    messages.append({"role": "user", "content": user_query})

    # Call Groq API
    headers = {
        "Authorization": f"Bearer {settings.GROQ_API_KEY}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": GROQ_MODEL,
        "messages": messages,
        "temperature": 0.3,
        "max_tokens": 1800
    }

    async with httpx.AsyncClient(timeout=30.0) as client:
        res = await client.post(GROQ_ENDPOINT, headers=headers, json=payload)
        if res.status_code != 200:
            raise RuntimeError(f"Groq API error ({res.status_code}): {res.text}")
        data = res.json()
        ai_reply = data["choices"][0]["message"]["content"]

    return {
        "answer": ai_reply,
        "sources": retrieved_sources,
        "model": GROQ_MODEL
    }
