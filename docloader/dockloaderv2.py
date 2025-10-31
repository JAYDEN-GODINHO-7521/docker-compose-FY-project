import os
import pdf4llm
from langchain_openai import OpenAIEmbeddings
from langchain_chroma import Chroma
from langchain_text_splitters import MarkdownHeaderTextSplitter
from langchain_core.documents import Document
from langchain.load import dumps, loads
import sqlite3


def docloader():
    # --- 1. CONFIGURATION ---
    PERSIST_DIRECTORY = "/db/chroma_db"
    DATA_FOLDER_PATH = os.path.join(os.getcwd(), 'data')
    DB_NAME = '/db/my_database.db'

    # Define all possible markdown headers for splitting
    HEADERS_TO_SPLIT_ON = [
        ("#", "Header 1"), ("##", "Header 2"), ("###", "Header 3"),
        ("####", "Header 4"), ("#####", "Header 5"), ("######", "Header 6"),
    ]
    MARKDOWN_SPLITTER = MarkdownHeaderTextSplitter(
        headers_to_split_on=HEADERS_TO_SPLIT_ON,
        strip_headers=False
    )

    # --- 2. LOAD & CHUNK DOCUMENTS ---

    # Get file paths for all files in the data folder
    file_paths = [
        os.path.join(DATA_FOLDER_PATH, f)
        for f in os.listdir(DATA_FOLDER_PATH)
        if os.path.isfile(os.path.join(DATA_FOLDER_PATH, f))
    ]

    # Process all PDFs into Markdown and split into chunks
    all_md_chunks = []
    for file_path in file_paths:
        md_text = pdf4llm.to_markdown(file_path)
        chunks = MARKDOWN_SPLITTER.split_text(md_text)
        all_md_chunks.extend(chunks)

    # --- 3. PREPARE EMBEDDING & TEXT DOCUMENTS ---

    embed_list = []
    textdb = []

    # Simplified and safer header extraction (removes repetitive try/except blocks)
    for i, chunk in enumerate(all_md_chunks):
        # Extract headers and join them into a single string for embedding page_content
        header_values = [
            chunk.metadata.get(name, "") for _, name in HEADERS_TO_SPLIT_ON
        ]
        header_string = "-".join(header_values)
        
        # Generate a unique ID based on the H1 and index
        doc_id = chunk.metadata.get("Header 1", "doc") + str(i)
        
        # Document for embedding (headers)
        emb_doc = Document(
            page_content=header_string,
            metadata={"id": doc_id}
        )

        # Document for storage (full text chunk)
        text_doc = Document(
            page_content=chunk.page_content,
            metadata={"id": doc_id}
        )

        embed_list.append(emb_doc)
        textdb.append(text_doc)

    # --- 4. CREATE VECTOR STORE (Chroma) ---

    # Initialize Embeddings
    embeddings = OpenAIEmbeddings(check_embedding_ctx_length=False, openai_api_key="sk-1234", base_url="http://mxbi-emb:8082/v1",model="mxbai-embed-large-v1-f16")


    # Create/Persist Vectorstore
    vectorstore = Chroma.from_documents(
        documents=embed_list,
        embedding=embeddings,
        persist_directory=PERSIST_DIRECTORY
    )

    # --- 5. STORE FULL TEXT IN SQLITE ---

    def create_and_insert_data(db_name, text_data):
        """Handles SQLite table creation and bulk insertion."""
        
        # Prepare data for insertion: [(id, text), (id, text), ...]
        data_to_insert = [(doc.metadata["id"], doc.page_content) for doc in text_data]
        
        create_table_query = '''
        CREATE TABLE IF NOT EXISTS Datastore (
            id TEXT PRIMARY KEY,
            text TEXT NOT NULL
        )
        '''
        insert_query = '''
        INSERT OR IGNORE INTO Datastore (id, text) 
        VALUES (?, ?);
        '''

        with sqlite3.connect(db_name) as connection:
            cursor = connection.cursor()
            
            # Ensure the table exists
            cursor.execute(create_table_query)
            
            # Bulk insert data
            cursor.executemany(insert_query, data_to_insert)
            
            connection.commit()

    create_and_insert_data(DB_NAME, textdb)

    print(f"Successfully processed {len(textdb)} chunks.")
    print(f"Vector store persisted to: {PERSIST_DIRECTORY}")
    print(f"Full text data stored in: {DB_NAME}")
    return True