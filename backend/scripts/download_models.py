"""Pre-download the embedding model and Tree-sitter grammars so the first analysis is fast
and the platform can then run offline."""

from app.core.config import get_settings


def main() -> None:
    settings = get_settings()
    print(f"Downloading embedding model {settings.model_name} …")
    from sentence_transformers import SentenceTransformer

    model = SentenceTransformer(settings.model_name, revision=settings.model_revision)
    print(f"  ok – embedding dimension {model.get_sentence_embedding_dimension()}")

    import tree_sitter_language_pack as tslp

    grammars = ["java", "c", "cpp", "javascript", "typescript", "go"]
    print(f"Downloading Tree-sitter grammars: {', '.join(grammars)} …")
    tslp.download(grammars)
    print("  ok")

    if settings.ai_perplexity_model:
        from transformers import AutoModelForCausalLM, AutoTokenizer

        print(f"Downloading perplexity model {settings.ai_perplexity_model} …")
        AutoTokenizer.from_pretrained(settings.ai_perplexity_model, revision=settings.model_revision)
        AutoModelForCausalLM.from_pretrained(settings.ai_perplexity_model, revision=settings.model_revision)
        print("  ok")


if __name__ == "__main__":
    main()
