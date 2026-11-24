def chunk_text(text: str, chunk_size: int = 800, overlap: int = 150) -> list[str]:
    """Split text into overlapping chunks, preferring to cut at paragraph or sentence ends."""
    text = " ".join(text.split())  # collapse messy whitespace/newlines
    if not text:
        return []

    chunks = []
    start = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))

        # If we're not at the very end, try to cut at a sentence end so we don't split mid-sentence
        if end < len(text):
            cut = text.rfind(". ", start, end)
            if cut > start + chunk_size // 2:  # only accept a cut that isn't too early
                end = cut + 1

        chunk = text[start:end].strip()
        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break
        start = max(end - overlap, start + 1)  # step back by `overlap`, but always move forward

    return chunks


if __name__ == "__main__":
    sample = "This is sentence number one. " * 100
    result = chunk_text(sample)
    print("number of chunks:", len(result))
    print("first chunk length:", len(result[0]))
    print("first chunk starts with:", result[0][:60])