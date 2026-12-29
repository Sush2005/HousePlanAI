
import json
import hashlib

from pathlib import Path

import numpy as np

from utils.material_documents_v1 import (
    build_material_documents,
)

from utils.material_embeddings_v1 import (
    MaterialEmbeddingEngine,
    MODEL_NAME,
    EMBEDDING_DIMENSION,
    MAX_LENGTH,
)


BACKEND_DIRECTORY = Path(
    __file__
).resolve().parents[1]

DEFAULT_STORE_DIRECTORY = (
    BACKEND_DIRECTORY
    / "generated"
    / "material_vector_store_v1"
)

STORE_VERSION = "1.0"


class MaterialVectorStore:

    def __init__(
        self,
        store_directory=None,
        embedding_engine=None,
    ):

        self.store_directory = Path(
            store_directory
            or DEFAULT_STORE_DIRECTORY
        )

        self.store_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.embedding_path = (
            self.store_directory / "embeddings.npy"
        )

        self.document_path = (
            self.store_directory / "documents.json"
        )

        self.manifest_path = (
            self.store_directory / "manifest.json"
        )

        self.engine = (
            embedding_engine
            or MaterialEmbeddingEngine()
        )

        self.documents = []
        self.embeddings = None

    # --------------------------------------------------------
    # 1. Knowledge base fingerprint
    # --------------------------------------------------------

    @staticmethod
    def calculate_fingerprint(documents):

        payload = json.dumps(
            documents,
            sort_keys=True,
            ensure_ascii=False,
        )

        return hashlib.sha256(
            payload.encode("utf-8")
        ).hexdigest()

    # --------------------------------------------------------
    # 2. Build vector store
    # --------------------------------------------------------

    def build(self, knowledge_base=None):

        documents = build_material_documents(
            knowledge_base
        )

        texts = [
            document["text"]
            for document in documents
        ]

        print(
            f"Generating embeddings for "
            f"{len(texts)} materials..."
        )

        embeddings = self.engine.encode(texts)

        manifest = {
            "version": STORE_VERSION,
            "model_name": MODEL_NAME,
            "embedding_dimension": EMBEDDING_DIMENSION,
            "max_length": MAX_LENGTH,
            "document_count": len(documents),
            "fingerprint": self.calculate_fingerprint(
                documents
            ),
        }

        np.save(
            self.embedding_path,
            embeddings,
            allow_pickle=False,
        )

        self.document_path.write_text(
            json.dumps(
                documents,
                indent=4,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

        self.manifest_path.write_text(
            json.dumps(manifest, indent=4),
            encoding="utf-8",
        )

        self.documents = documents
        self.embeddings = embeddings

        print("Material vector store created.")
        print("Embedding shape:", embeddings.shape)

        return manifest

    # --------------------------------------------------------
    # 3. Load existing vector store
    # --------------------------------------------------------

    def load(self, knowledge_base=None):

        if not all(
            path.exists()
            for path in [
                self.embedding_path,
                self.document_path,
                self.manifest_path,
            ]
        ):
            return False

        try:

            manifest = json.loads(
                self.manifest_path.read_text(
                    encoding="utf-8"
                )
            )

            documents = json.loads(
                self.document_path.read_text(
                    encoding="utf-8"
                )
            )

            embeddings = np.load(
                self.embedding_path,
                allow_pickle=False,
            )

            current_documents = (
                build_material_documents(
                    knowledge_base
                )
            )

            current_fingerprint = (
                self.calculate_fingerprint(
                    current_documents
                )
            )

            if (
                manifest["version"] != STORE_VERSION
                or manifest["model_name"] != MODEL_NAME
                or manifest["max_length"] != MAX_LENGTH
                or manifest["embedding_dimension"]
                != EMBEDDING_DIMENSION
                or manifest["fingerprint"]
                != current_fingerprint
            ):
                return False

            if (
                self.calculate_fingerprint(documents)
                != current_fingerprint
            ):
                return False

            if manifest["document_count"] != len(documents):
                return False

            if embeddings.shape != (
                len(documents),
                EMBEDDING_DIMENSION,
            ):
                return False

            if not np.isfinite(embeddings).all():
                return False

            if not np.allclose(
                np.linalg.norm(embeddings, axis=1),
                1.0,
                atol=1e-4,
            ):
                return False

            self.documents = documents
            self.embeddings = embeddings

            print("Existing material vector store loaded.")

            return True

        except (
            OSError,
            ValueError,
            KeyError,
            TypeError,
        ):

            return False

    # --------------------------------------------------------
    # 4. Load or rebuild automatically
    # --------------------------------------------------------

    def initialize(self, knowledge_base=None):

        if self.load(knowledge_base):
            return "loaded"

        self.build(knowledge_base)

        return "built"

    # --------------------------------------------------------
    # 5. Semantic search
    # --------------------------------------------------------

    def search(
        self,
        query,
        top_k=3,
        category=None,
        allowed_material_ids=None,
    ):

        if self.embeddings is None:
            raise RuntimeError(
                "Initialize the vector store first."
            )

        if type(top_k) is not int or top_k < 1:
            raise ValueError(
                "top_k must be a positive integer."
            )

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        allowed_ids = (
            set(allowed_material_ids)
            if allowed_material_ids is not None
            else None
        )

        candidate_indices = []

        for index, document in enumerate(
            self.documents
        ):

            if (
                category is not None
                and document["metadata"]["category"]
                != category
            ):
                continue

            if (
                allowed_ids is not None
                and document["id"] not in allowed_ids
            ):
                continue

            candidate_indices.append(index)

        if not candidate_indices:
            return []

        query_embedding = (
            self.engine.encode_query(query)
        )

        candidate_embeddings = self.embeddings[
            candidate_indices
        ]

        # Both document and query vectors are normalized.
        # Their dot product equals cosine similarity.

        similarities = (
            candidate_embeddings @ query_embedding
        )

        results = []

        for position, index in enumerate(
            candidate_indices
        ):

            document = self.documents[index]

            similarity = float(
                np.clip(
                    similarities[position],
                    -1.0,
                    1.0,
                )
            )

            results.append({
                "material_id": document["id"],
                "name": document["metadata"]["name"],
                "category": document["metadata"]["category"],
                "similarity": round(similarity, 6),
                "document": document["text"],
                "metadata": document["metadata"],
                "sources": document["sources"],
            })

        results.sort(
            key=lambda item: (
                -item["similarity"],
                item["material_id"],
            )
        )

        return results[:top_k]
