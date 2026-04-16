import os
import shutil
import uuid
import json
from typing import List, Dict, Optional, Tuple
from pathlib import Path
from fastapi import FastAPI, Request, UploadFile, File, Form, Cookie, HTTPException, BackgroundTasks, Response
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn
import zipfile
import io
from io import BytesIO

from utils.pdf_processor import PdfProcessor
from utils.data_handler import DataHandler

app = FastAPI(title="Nexora - Salary Slip Generator")

# Mount static and templates
BASE_DIR = Path(__file__).resolve().parent
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/process")
async def process_files(
    template: UploadFile = File(...),
    data: UploadFile = File(...)
):
    try:
        template_bytes = await template.read()
        data_bytes = await data.read()
        
        # Extract PDF slugs
        pdf_proc = PdfProcessor(template_bytes)
        placeholders = pdf_proc.get_placeholders()
            
        # Extract Data columns and row count
        data_proc = DataHandler(data_bytes, data.filename)
        columns = data_proc.get_columns()
        row_count = data_proc.get_row_count()
            
        return {
            "placeholders": placeholders,
            "columns": columns,
            "row_count": row_count
        }
    except Exception as e:
        logger.error(f"Processing error: {e}")
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/audit_row")
async def audit_row(
    template: UploadFile = File(...),
    data: UploadFile = File(...),
    mapping: str = Form(...),
    row_index: int = Form(0),
    filename_column: Optional[str] = Form(None)
):
    try:
        template_bytes = await template.read()
        data_bytes = await data.read()
        mapping_dict = json.loads(mapping)
        
        data_handler = DataHandler(data_bytes, data.filename)
        data_dicts = data_handler.get_data_as_dicts(mapping_dict)
        
        if row_index >= len(data_dicts):
            raise HTTPException(status_code=404, detail="Row index out of range")
            
        pdf_proc = PdfProcessor(template_bytes)
        # For audit, we don't need complex offsets yet, but we'll extract them if sent
        pdf_bytes = pdf_proc.generate_document(data_dicts[row_index])
        
        return Response(content=pdf_bytes, media_type="application/pdf")
    except Exception as e:
        logger.error(f"Audit error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/discharge")
async def discharge_batch(
    template: UploadFile = File(...),
    data: UploadFile = File(...),
    mapping: str = Form(...),
    filename_column: Optional[str] = Form(None)
):
    try:
        template_bytes = await template.read()
        data_bytes = await data.read()
        mapping_dict = json.loads(mapping)
        
        data_handler = DataHandler(data_bytes, data.filename)
        data_dicts = data_handler.get_data_as_dicts(mapping_dict)
        
        pdf_proc = PdfProcessor(template_bytes)
        results = pdf_proc.generate_documents(
            data_dicts, 
            filename_column=filename_column
        )
        
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w") as zf:
            for filename, content in results:
                zf.writestr(filename, content)
                
        zip_buffer.seek(0)
        return Response(
            content=zip_buffer.getvalue(),
            media_type="application/x-zip-compressed",
            headers={"Content-Disposition": "attachment; filename=Nexora_Discharge_Batch.zip"}
        )
    except Exception as e:
        logger.error(f"Discharge error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/get_names")
async def get_names(
    data: UploadFile = File(...),
    filename_column: Optional[str] = Form(None)
):
    try:
        data_bytes = await data.read()
        data_handler = DataHandler(data_bytes, data.filename)
        
        if not filename_column:
            # Fallback to sequential if no column selected
            count = data_handler.get_row_count()
            return {"names": [f"Record #{i+1}" for i in range(count)]}
            
        # Get actual column data
        df = data_handler.df
        if filename_column in df.columns:
            names = df[filename_column].astype(str).tolist()
            return {"names": names}
        else:
            count = data_handler.get_row_count()
            return {"names": [f"Record #{i+1}" for i in range(count)]}
    except Exception as e:
        logger.error(f"Get names error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8001)
