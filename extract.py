import os
import pdfplumber

PDF_FOLDER = r"C:\Users\LENOVO\OneDrive\Desktop\Finadv\Data"
OUTPUT_FOLDER = "/extracted_chunks/"
CHUNK_SIZE = 500
OVERLAP = 50

def chunk_text(text, chunk_size=500, overlap=50):
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start += chunk_size - overlap
    return chunks

def process_pdfs(pdf_folder, output_folder):
    for subdir, dirs, files in os.walk(pdf_folder):
        for file in files:
            if file.endswith(".pdf"):
                pdf_path = os.path.join(subdir, file)
                print(f"Processing {pdf_path}")
                
                with pdfplumber.open(pdf_path) as pdf:
                    full_text = ""
                    for page in pdf.pages:
                        text = page.extract_text()
                        if text:
                            full_text += text + "\n"
                
                chunks = chunk_text(full_text, CHUNK_SIZE, OVERLAP)
                
                # Save chunks as text files
                save_dir = os.path.join(output_folder, os.path.basename(subdir))
                os.makedirs(save_dir, exist_ok=True)
                for i, chunk in enumerate(chunks):
                    chunk_file = os.path.join(save_dir, f"{file[:-4]}_chunk{i}.txt")
                    with open(chunk_file, "w", encoding="utf-8") as f:
                        f.write(chunk)

if __name__ == "__main__":
    process_pdfs(PDF_FOLDER, OUTPUT_FOLDER)
