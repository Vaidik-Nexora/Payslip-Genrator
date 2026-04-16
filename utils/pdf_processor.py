import fitz
from typing import List, Dict, Optional, Tuple

class PdfProcessor:
    def __init__(self, template_bytes: bytes):
        self.template_bytes = template_bytes

    def get_placeholders(self) -> List[str]:
        """
        Extract all slugs in the format {placeholder} from the PDF text.
        """
        doc = fitz.open(stream=self.template_bytes, filetype="pdf")
        placeholders = set()
        
        import re
        pattern = re.compile(r"\{([A-Za-z0-9_]+)\}")
        
        for page in doc:
            text = page.get_text("text")
            matches = pattern.findall(text)
            for match in matches:
                placeholders.add(match)
        
        doc.close()
        return list(sorted(placeholders))

    def generate_document(self, data: Dict[str, str], offsets: Dict[str, Tuple[float, float]] = None) -> bytes:
        """
        Generate a new PDF document with placeholders replaced by data values.
        Supports manual (dx, dy) offsets for each field.
        """
        doc = fitz.open(stream=self.template_bytes, filetype="pdf")
        offsets = offsets or {}
        
        for page in doc:
            replacements = []
            for key, value in data.items():
                slug = "{" + key + "}"
                text_instances = page.search_for(slug)
                
                # Get offset for this specific key
                dx, dy = offsets.get(key, (0, 0))
                
                for inst in text_instances:
                    # THIEVE STYLE: Extract exact styling from the source PDF slug
                    style = {"font": "hebo", "size": 10, "color": 0}
                    try:
                        text_dict = page.get_text("dict", clip=inst)
                        for block in text_dict.get("blocks", []):
                            for line in block.get("lines", []):
                                for span in line.get("spans", []):
                                    style["font"] = span["font"]
                                    style["size"] = span["size"]
                                    style["color"] = span["color"]
                                    break
                    except Exception:
                        pass # Fallback to default hebo
                        
                    # Inflate redaction rect by 1pt to ensure full coverage
                    redact_rect = fitz.Rect(inst.x0 - 1, inst.y0 - 1, inst.x1 + 1, inst.y1 + 1)
                    page.add_redact_annot(redact_rect, text="")
                    replacements.append((inst, value, dx, dy, style))
            
            # Apply redactions to remove the slugs
            page.apply_redactions()
            
            # Insert new texts
            for inst, value, dx, dy, style in replacements:
                # Calculate baseline Point, inflate by manual offsets
                # Nudge down slightly ( +1.0 ) for better baseline alignment
                pt = fitz.Point(inst.x0 + dx, (inst.y1 - 1.5) + dy + 1.0)
                text_val = str(value) if value is not None else ""
                
                # Insert text using THIEVED style for 100% fidelity
                try:
                    page.insert_text(
                        pt, 
                        text_val, 
                        fontname=style["font"], 
                        fontsize=style["size"], 
                        color=style["color"],
                        rotate=page.rotation # Synchronize with page rotation (Landscape/Portrait)
                    )
                except Exception:
                    # Final fallback if extracted font is incompatible
                    page.insert_text(pt, text_val, fontname="hebo", fontsize=style["size"], color=(0,0,0), rotate=page.rotation)
                
        out_pdf = doc.write()
        doc.close()
        return out_pdf

    def generate_documents(self, data_rows: List[Dict[str, str]], filename_column: str = None, offsets: Dict[str, Tuple[float, float]] = None) -> List[Tuple[str, bytes]]:
        """
        Generate multiple documents from a list of data rows.
        Returns list of (filename, content).
        """
        results = []
        for i, row in enumerate(data_rows):
            doc_bytes = self.generate_document(row, offsets=offsets)
            
            # Handle filename
            filename = f"payslip_{i+1}.pdf"
            if filename_column and filename_column in row:
                base_name = str(row[filename_column]).strip()
                # Remove invalid chars
                base_name = "".join(c for c in base_name if c.isalnum() or c in " ._-")
                if base_name:
                    filename = f"{base_name}.pdf"
            
            results.append((filename, doc_bytes))
        return results
