import os
import uuid

from dotenv import load_dotenv
from pypdf import PdfReader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from qdrant_client import QdrantClient, models

load_dotenv()

# --------------------------------
# Config
# --------------------------------

QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
COLLECTION_NAME = os.getenv("QDRANT_COLLECTION", "prowess")

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
VECTOR_SIZE = 384

PDF_DIR = "data/scraped_pdfs"
SKIP_FILES = {"all_pages.pdf"}   # combined file skip, warna data duplicate hoga
BATCH_SIZE = 32

if not QDRANT_URL or not QDRANT_API_KEY:
    raise ValueError("QDRANT_URL or QDRANT_API_KEY missing in .env")


# --------------------------------
# 1. Read PDFs
# --------------------------------

pdf_files = sorted(
    f for f in os.listdir(PDF_DIR)
    if f.lower().endswith(".pdf") and f not in SKIP_FILES
)

if not pdf_files:
    raise SystemExit(f"{PDF_DIR} mein koi PDF nahi mili. Pehle scraper chalao.")

documents = []   # (source_file, text)

for pdf_name in pdf_files:

    reader = PdfReader(os.path.join(PDF_DIR, pdf_name))

    text = ""

    for page in reader.pages:

        page_text = page.extract_text()

        if page_text:
            text += page_text + "\n"

    if text.strip():
        documents.append((pdf_name, text))
        print(f"Extracted: {pdf_name}")
    else:
        print(f"Empty text, skipped: {pdf_name}")

print("PDF text extracted.")


# --------------------------------
# 2. Split Text
# --------------------------------

splitter = RecursiveCharacterTextSplitter(
    chunk_size=700,
    chunk_overlap=150
)

records = []

for source, text in documents:

    for i, chunk in enumerate(splitter.split_text(text)):

        records.append(
            {
                "text": chunk,
                "source": source,
                "chunk": i
            }
        )

print("Total chunks:", len(records))

if not records:
    raise SystemExit("Koi chunk nahi bana. PDFs check karo.")


# --------------------------------
# 3. Qdrant Cloud
# (embeddings Qdrant cloud khud banata hai, local model nahi chahiye)
# --------------------------------

client = QdrantClient(
    url=QDRANT_URL,
    api_key=QDRANT_API_KEY,
    cloud_inference=True,
    timeout=120
)


# --------------------------------
# Delete Old Collection
# --------------------------------

if client.collection_exists(COLLECTION_NAME):

    client.delete_collection(COLLECTION_NAME)

    print("Old collection deleted.")

else:

    print("No old collection found.")


# --------------------------------
# Create New Collection
# --------------------------------

client.create_collection(
    collection_name=COLLECTION_NAME,
    vectors_config=models.VectorParams(
        size=VECTOR_SIZE,
        distance=models.Distance.COSINE
    )
)


# --------------------------------
# 4. Store Data
# --------------------------------

total = 0

for i in range(0, len(records), BATCH_SIZE):

    batch = records[i:i + BATCH_SIZE]

    points = [
        models.PointStruct(
            id=str(uuid.uuid4()),
            vector=models.Document(
                text=r["text"],
                model=EMBEDDING_MODEL
            ),
            payload=r
        )
        for r in batch
    ]

    client.upsert(
        collection_name=COLLECTION_NAME,
        points=points
    )

    total += len(batch)

    print(f"Uploaded {total}/{len(records)}")


print("Data stored in Qdrant!")

print("Total documents:", client.count(COLLECTION_NAME).count)