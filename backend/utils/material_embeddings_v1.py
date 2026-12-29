
import numpy as np
import torch

from transformers import AutoTokenizer, AutoModel


MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

EMBEDDING_DIMENSION = 384

MAX_LENGTH = 256


class MaterialEmbeddingEngine:

    def __init__(self, device=None):

        self.model_name = MODEL_NAME

        self.device = torch.device(
            device or (
                "cuda"
                if torch.cuda.is_available()
                else "cpu"
            )
        )

        self.tokenizer = None
        self.model = None

    # --------------------------------------------------------
    # 1. Lazy model loading
    # --------------------------------------------------------

    def load_model(self):

        if self.model is not None:
            return

        print("Loading material embedding model...")
        print("Model:", self.model_name)
        print("Device:", self.device)

        self.tokenizer = AutoTokenizer.from_pretrained(
            self.model_name
        )

        self.model = AutoModel.from_pretrained(
            self.model_name
        )

        self.model.to(self.device)
        self.model.eval()

        print("Embedding model loaded successfully.")

    # --------------------------------------------------------
    # 2. Mean pooling
    # --------------------------------------------------------

    @staticmethod
    def mean_pooling(token_embeddings, attention_mask):

        expanded_mask = (
            attention_mask
            .unsqueeze(-1)
            .expand(token_embeddings.size())
            .float()
        )

        summed_embeddings = torch.sum(
            token_embeddings * expanded_mask,
            dim=1,
        )

        summed_mask = torch.clamp(
            expanded_mask.sum(dim=1),
            min=1e-9,
        )

        return summed_embeddings / summed_mask

    # --------------------------------------------------------
    # 3. Generate embeddings
    # --------------------------------------------------------

    def encode(self, texts, batch_size=16):

        if isinstance(texts, str):
            texts = [texts]

        if not texts:
            raise ValueError("No texts provided.")

        if any(
            not isinstance(text, str)
            or not text.strip()
            for text in texts
        ):
            raise ValueError(
                "Every text must be a non-empty string."
            )

        if type(batch_size) is not int or batch_size < 1:
            raise ValueError("Invalid batch size.")

        self.load_model()

        embeddings = []

        for start in range(
            0, len(texts), batch_size
        ):

            batch = texts[
                start:start + batch_size
            ]

            inputs = self.tokenizer(
                batch,
                padding=True,
                truncation=True,
                max_length=MAX_LENGTH,
                return_tensors="pt",
            )

            inputs = {
                key: value.to(self.device)
                for key, value in inputs.items()
            }

            with torch.inference_mode():

                outputs = self.model(**inputs)

                pooled = self.mean_pooling(
                    outputs.last_hidden_state,
                    inputs["attention_mask"],
                )

                normalized = (
                    torch.nn.functional.normalize(
                        pooled,
                        p=2,
                        dim=1,
                    )
                )

            embeddings.append(
                normalized.cpu().numpy()
            )

        result = np.concatenate(
            embeddings,
            axis=0,
        ).astype(np.float32)

        if result.shape != (
            len(texts),
            EMBEDDING_DIMENSION,
        ):
            raise ValueError(
                f"Unexpected embedding shape: "
                f"{result.shape}"
            )

        if not np.isfinite(result).all():
            raise ValueError(
                "Invalid embedding values detected."
            )

        return result

    # --------------------------------------------------------
    # 4. Encode individual search query
    # --------------------------------------------------------

    def encode_query(self, query):

        return self.encode([query])[0]
