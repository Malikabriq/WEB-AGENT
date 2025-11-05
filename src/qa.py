from transformers import pipeline, AutoTokenizer, AutoModelForSeq2SeqLM

def answer(docs, query):
    if not docs:
        return "❌ No documents stored. Crawl first."

    context = "\n\n".join(d["page_content"] for d in docs)[:7000]

    model_name = "google/flan-t5-small"
    tokenizer = AutoTokenizer.from_pretrained(model_name)
    model = AutoModelForSeq2SeqLM.from_pretrained(model_name)
    qa = pipeline("text2text-generation", model=model, tokenizer=tokenizer)

    prompt = (
        f"Use only this context:\n{context}\n\n"
        f"Question: {query}\n\n"
        "If answer is not in context, reply: ❌ Not found."
    )

    return qa(prompt)[0]["generated_text"]