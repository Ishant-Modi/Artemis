"""
PDF Generator Tool for Phi Framework.
Converts Markdown content to PDF format using ReportLab with professional IEEE formatting.
"""
import os
import re
import traceback
from typing import Optional
from phi.tools.toolkit import Toolkit
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib.colors import black
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY

# Try to import chardet for encoding detection, but don't require it
try:
    import chardet
    HAS_CHARDET = True
except ImportError:
    HAS_CHARDET = False


class PDFGeneratorTool(Toolkit):
    """Tool to generate PDF files from Markdown content with professional formatting."""
    
    def __init__(self):
        super().__init__(name="pdf_generator")
        self.styles = getSampleStyleSheet()
        self._setup_custom_styles()
    
    def _read_file_with_fallback(self, file_path: str) -> str:
        """
        Read a file with encoding fallback to handle various encodings.
        
        Args:
            file_path: Path to the file to read
            
        Returns:
            File contents as string
        """
        encodings = ['utf-8', 'utf-8-sig', 'latin-1', 'cp1252', 'iso-8859-1']
        
        # Try to detect encoding first if chardet is available
        if HAS_CHARDET:
            try:
                with open(file_path, 'rb') as f:
                    raw_data = f.read()
                    detected = chardet.detect(raw_data)
                    if detected['encoding'] and detected['confidence'] > 0.7:
                        detected_encoding = detected['encoding'].lower()
                        if detected_encoding not in [e.lower() for e in encodings]:
                            encodings.insert(0, detected_encoding)
            except Exception:
                pass
        
        # Try each encoding
        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    return f.read()
            except UnicodeDecodeError:
                continue
            except Exception:
                continue
        
        # Last resort: read with error replacement
        try:
            with open(file_path, 'r', encoding='utf-8', errors='replace') as f:
                content = f.read()
                print(f"[WARNING] File contained invalid UTF-8 characters, replaced with '?'")
                return content
        except Exception as e:
            raise IOError(f"Could not read file {file_path} with any encoding: {e}")
    
    def _setup_custom_styles(self):
        """Setup custom paragraph styles for IEEE format with professional typography."""
        
        # Title style - Large, bold, centered
        self.title_style = ParagraphStyle(
            'CustomTitle',
            parent=self.styles['Heading1'],
            fontSize=18,
            textColor=black,
            spaceAfter=18,
            spaceBefore=24,
            alignment=TA_CENTER,
            fontName='Times-Bold',  # Use Times for formal academic look
            leading=22
        )
        
        # Section heading style (I., II., III.) - Bold, larger font
        self.section_style = ParagraphStyle(
            'CustomSection',
            parent=self.styles['Heading1'],
            fontSize=14,
            textColor=black,
            spaceAfter=12,
            spaceBefore=18,
            alignment=TA_LEFT,
            fontName='Times-Bold',  # Bold for emphasis
            leading=18
            # Note: We uppercase the text manually when using this style
        )
        
        # Subsection style (A., B., C.) - Bold, medium font
        self.subsection_style = ParagraphStyle(
            'CustomSubsection',
            parent=self.styles['Heading2'],
            fontSize=12,
            textColor=black,
            spaceAfter=10,
            spaceBefore=12,
            alignment=TA_LEFT,
            fontName='Times-Bold',  # Bold subsections
            leading=15
        )
        
        # Normal text style - Formal, justified
        self.normal_style = ParagraphStyle(
            'CustomNormal',
            parent=self.styles['Normal'],
            fontSize=11,
            textColor=black,
            spaceAfter=8,
            alignment=TA_JUSTIFY,  # Justified text for formal look
            fontName='Times-Roman',  # Times Roman for formal academic documents
            leading=14  # Line spacing for better readability
        )
        
        # Abstract style - Slightly smaller, italic emphasis
        self.abstract_style = ParagraphStyle(
            'CustomAbstract',
            parent=self.styles['Normal'],
            fontSize=10,
            textColor=black,
            spaceAfter=10,
            alignment=TA_JUSTIFY,
            fontName='Times-Roman',
            leading=13
        )
        
        # Keywords style
        self.keywords_style = ParagraphStyle(
            'CustomKeywords',
            parent=self.styles['Normal'],
            fontSize=10,
            textColor=black,
            spaceAfter=12,
            alignment=TA_LEFT,
            fontName='Times-Roman',
            leading=12
        )
        
        # Reference style - Smaller font, hanging indent
        self.reference_style = ParagraphStyle(
            'CustomReference',
            parent=self.styles['Normal'],
            fontSize=9,
            textColor=black,
            spaceAfter=6,
            alignment=TA_LEFT,
            fontName='Times-Roman',
            leading=11,
            leftIndent=0.3*inch,
            firstLineIndent=-0.3*inch  # Hanging indent for references
        )
        
        # Abstract heading style
        self.abstract_heading_style = ParagraphStyle(
            'CustomAbstractHeading',
            parent=self.styles['Heading1'],
            fontSize=12,
            textColor=black,
            spaceAfter=8,
            spaceBefore=16,
            alignment=TA_LEFT,
            fontName='Times-Bold',
            leading=15
        )
    
    def _header_footer(self, canvas_obj, doc):
        """Add header and footer to each page."""
        canvas_obj.saveState()
        
        # Get page dimensions
        page_width = doc.pagesize[0]
        page_height = doc.pagesize[1]
        
        # Header - Add a subtle line at top
        canvas_obj.setStrokeColor(black)
        canvas_obj.setLineWidth(0.5)
        header_y = page_height - 50
        canvas_obj.line(72, header_y, page_width - 72, header_y)
        
        # Footer - Page number centered
        canvas_obj.setFont('Times-Roman', 9)
        page_num = canvas_obj.getPageNumber()
        text = f"Page {page_num}"
        canvas_obj.drawCentredString(page_width / 2.0, 30, text)
        
        # Footer line
        canvas_obj.line(72, 50, page_width - 72, 50)
        
        canvas_obj.restoreState()
    
    def markdown_to_pdf(self, markdown_content: str, output_file: str = "report.pdf") -> str:
        """
        Convert Markdown content to PDF file with professional formatting.
        
        Args:
            markdown_content: The Markdown text content to convert
            output_file: Name of the output PDF file (default: report.pdf)
            
        Returns:
            Success message with file path
        """
        try:
            # Normalize output file path
            if os.path.isabs(output_file):
                pdf_path = output_file
            else:
                # If relative path, use current directory
                current_dir = os.getcwd()
                pdf_path = os.path.join(current_dir, output_file)
            
            # Ensure directory exists
            pdf_dir = os.path.dirname(pdf_path)
            if pdf_dir and not os.path.exists(pdf_dir):
                os.makedirs(pdf_dir, exist_ok=True)
            
            # Create PDF document with custom header/footer
            doc = SimpleDocTemplate(
                pdf_path,
                pagesize=letter,
                rightMargin=72,  # 1 inch margins
                leftMargin=72,
                topMargin=90,  # Extra space for header
                bottomMargin=72,
                title="Research Report",
                author="Research Assistant"
            )
            
            # Build PDF content
            story = []
            
            # Parse markdown and convert to PDF elements
            lines = markdown_content.split('\n')
            current_paragraph = []
            in_abstract = False
            in_keywords = False
            in_references = False
            
            i = 0
            while i < len(lines):
                line = lines[i].strip()
                
                # Skip empty lines that are just whitespace (but handle paragraph breaks)
                if not line:
                    if current_paragraph:
                        text = ' '.join(current_paragraph)
                        # Determine style based on context
                        if in_references:
                            style = self.reference_style
                        elif in_abstract and not in_keywords:
                            style = self.abstract_style
                        elif in_keywords:
                            style = self.keywords_style
                        else:
                            style = self.normal_style
                        
                        # Create paragraph with proper formatting
                        formatted_text = self._clean_html(text)
                        story.append(Paragraph(formatted_text, style))
                        story.append(Spacer(1, 0.12*inch))
                        current_paragraph = []
                    i += 1
                    continue
                
                # Check for markdown headings (#, ##, ###, etc.) and strip markdown syntax
                # This must be checked BEFORE section headers to properly strip markdown
                heading_match = re.match(r'^(#+)\s+(.+)$', line)
                if heading_match:
                    if current_paragraph:
                        text = ' '.join(current_paragraph)
                        style = self.abstract_style if in_abstract else self.normal_style
                        story.append(Paragraph(self._clean_html(text), style))
                        story.append(Spacer(1, 0.12*inch))
                        current_paragraph = []
                    
                    heading_level = len(heading_match.group(1))  # Number of # symbols
                    heading_text = heading_match.group(2).strip() if heading_match.group(2) else ""  # Text without markdown
                    
                    # Remove any remaining markdown syntax from heading text
                    heading_text = re.sub(r'^#+\s*', '', heading_text).strip() if heading_text else ""
                    
                    # Skip if heading text is empty
                    if not heading_text:
                        i += 1
                        continue
                    
                    # Handle H1 (title) - Single #
                    if heading_level == 1:
                        story.append(Paragraph(self._clean_html(f"<b>{heading_text}</b>"), self.title_style))
                        story.append(Spacer(1, 0.3*inch))
                    # Handle H2 - ## (usually sections)
                    elif heading_level == 2:
                        # Check if it's a numbered section (I., II., etc.) or just a heading
                        section_match = re.match(r'^(I{1,3}|IV|VI{0,3}|IX|XI{0,3}|XIV|XVI{0,3}|XIX|XXI{0,3})\.\s+(.+)$', heading_text, re.IGNORECASE)
                        if section_match:
                            section_num, section_title = section_match.groups()
                            if section_num and section_title:
                                formatted_section = f"{section_num.upper()}. {section_title.upper()}"
                                story.append(Paragraph(self._clean_html(f"<b>{formatted_section}</b>"), self.section_style))
                            else:
                                # Fallback to regular heading
                                story.append(Paragraph(self._clean_html(f"<b>{heading_text.upper()}</b>"), self.section_style))
                        else:
                            # Regular H2 heading
                            story.append(Paragraph(self._clean_html(f"<b>{heading_text.upper()}</b>"), self.section_style))
                        story.append(Spacer(1, 0.15*inch))
                    # Handle H3, H4, H5, H6 - ###, ####, etc. (subsections)
                    else:
                        # Check if it's a numbered subsection (A., I-A, etc.)
                        subsection_match = re.match(r'^([IVX]+[-]?[A-Z]|[A-Z])\.?\s+(.+)$', heading_text, re.IGNORECASE)
                        if subsection_match and len(heading_text) < 200:
                            # It's a numbered subsection
                            story.append(Paragraph(self._clean_html(f"<b>{heading_text}</b>"), self.subsection_style))
                        else:
                            # Regular subsection heading
                            story.append(Paragraph(self._clean_html(f"<b>{heading_text}</b>"), self.subsection_style))
                        story.append(Spacer(1, 0.1*inch))
                    
                    in_abstract = False
                    in_keywords = False
                    i += 1
                    continue
                
                # Check for section headers (I., II., III., etc.)
                section_match = re.match(r'^(I{1,3}|IV|VI{0,3}|IX|XI{0,3}|XIV|XVI{0,3}|XIX|XXI{0,3})\.\s+(.+)$', line, re.IGNORECASE)
                if section_match and section_match.groups():
                    if current_paragraph:
                        text = ' '.join(current_paragraph)
                        story.append(Paragraph(self._clean_html(text), self.normal_style))
                        story.append(Spacer(1, 0.12*inch))
                        current_paragraph = []
                    section_num, section_title = section_match.groups()
                    if section_num and section_title:
                        formatted_section = f"{section_num.upper()}. {section_title.upper()}"
                        story.append(Paragraph(self._clean_html(f"<b>{formatted_section}</b>"), self.section_style))
                        story.append(Spacer(1, 0.15*inch))
                    in_abstract = False
                    in_keywords = False
                    i += 1
                    continue
                
                # Check for subsection headers (A., B., C., etc. or I-A, II-B)
                subsection_match = re.match(r'^([IVX]+[-]?[A-Z]|[A-Z])\.?\s+(.+)$', line, re.IGNORECASE)
                if subsection_match and subsection_match.groups() and len(line) < 200:  # Likely a heading if short
                    if current_paragraph:
                        text = ' '.join(current_paragraph)
                        story.append(Paragraph(self._clean_html(text), self.normal_style))
                        story.append(Spacer(1, 0.12*inch))
                        current_paragraph = []
                    subsection_title = line.strip()
                    if subsection_title:  # Ensure not empty
                        story.append(Paragraph(self._clean_html(f"<b>{subsection_title}</b>"), self.subsection_style))
                        story.append(Spacer(1, 0.1*inch))
                    i += 1
                    continue
                
                # Check for Abstract
                if line.upper().strip().startswith('ABSTRACT') and len(line) < 50:
                    if current_paragraph:
                        text = ' '.join(current_paragraph)
                        story.append(Paragraph(self._clean_html(text), self.normal_style))
                        story.append(Spacer(1, 0.12*inch))
                        current_paragraph = []
                    story.append(Paragraph(self._clean_html("<b>ABSTRACT</b>"), self.abstract_heading_style))
                    story.append(Spacer(1, 0.1*inch))
                    in_abstract = True
                    in_keywords = False
                    i += 1
                    continue
                
                # Check for Keywords
                if 'KEYWORDS' in line.upper() and (line.upper().strip() == 'KEYWORDS' or len(line) < 50):
                    if current_paragraph:
                        text = ' '.join(current_paragraph)
                        story.append(Paragraph(self._clean_html(text), self.abstract_style))
                        story.append(Spacer(1, 0.1*inch))
                        current_paragraph = []
                    if line.upper().strip() != 'KEYWORDS':
                        # Extract keywords content
                        keywords_text = line.replace('Keywords:', '').replace('KEYWORDS:', '').strip()
                        if keywords_text:
                            story.append(Paragraph(self._clean_html(f"<b>Keywords:</b> {keywords_text}"), self.keywords_style))
                    else:
                        story.append(Paragraph(self._clean_html("<b>Keywords</b>"), self.abstract_heading_style))
                    story.append(Spacer(1, 0.15*inch))
                    in_abstract = False
                    in_keywords = True
                    i += 1
                    continue
                
                # Check for References
                if 'REFERENCES' in line.upper() and (line.upper().strip() == 'REFERENCES' or len(line) < 50):
                    if current_paragraph:
                        text = ' '.join(current_paragraph)
                        story.append(Paragraph(self._clean_html(text), self.normal_style))
                        story.append(Spacer(1, 0.12*inch))
                        current_paragraph = []
                    story.append(PageBreak())
                    story.append(Paragraph(self._clean_html("<b>REFERENCES</b>"), self.section_style))
                    story.append(Spacer(1, 0.15*inch))
                    in_references = True
                    in_abstract = False
                    in_keywords = False
                    i += 1
                    continue
                
                # Check if this line is part of a reference (starts with [1], [2], etc.)
                if in_references and re.match(r'^\[(\d+)\]', line):
                    if current_paragraph:
                        text = ' '.join(current_paragraph)
                        story.append(Paragraph(self._clean_html(text), self.reference_style))
                        story.append(Spacer(1, 0.08*inch))
                        current_paragraph = []
                    current_paragraph.append(line)
                    i += 1
                    continue
                
                # Regular text - accumulate into paragraphs
                # Strip any markdown heading symbols that might have slipped through
                clean_line = re.sub(r'^#+\s*', '', line).strip()
                if clean_line:  # Only add non-empty lines after cleaning
                    current_paragraph.append(clean_line)
                i += 1
            
            # Add remaining paragraph
            if current_paragraph:
                text = ' '.join(current_paragraph)
                if in_references:
                    style = self.reference_style
                elif in_abstract:
                    style = self.abstract_style
                elif in_keywords:
                    style = self.keywords_style
                else:
                    style = self.normal_style
                story.append(Paragraph(self._clean_html(text), style))
            
            # Build PDF with header/footer
            doc.build(story, onFirstPage=self._header_footer, onLaterPages=self._header_footer)
            
            return f"PDF file successfully created: {pdf_path}"
        
        except Exception as e:
            error_msg = f"Error generating PDF: {str(e)}"
            print(f"ERROR: {error_msg}")
            traceback.print_exc()
            return error_msg
    
    def _clean_html(self, text: str) -> str:
        """Clean and escape HTML/XML special characters for ReportLab, preserving formatting."""
        if not text:
            return ""
        
        # CRITICAL: Remove any markdown heading symbols (#) that might have slipped through
        # This ensures no ### appears in the final PDF
        text = re.sub(r'^#+\s*', '', text)  # Remove # at start of line
        text = re.sub(r'\s+#+\s*', ' ', text)  # Remove # in middle (with spaces)
        text = re.sub(r'\s+#+$', '', text)  # Remove # at end of line
        
        # First, replace markdown formatting with HTML tags
        text = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', text, flags=re.DOTALL)
        text = re.sub(r'\*(.+?)\*', r'<i>\1</i>', text, flags=re.DOTALL)
        text = re.sub(r'`(.+?)`', r'<font name="Courier">\1</font>', text, flags=re.DOTALL)
        
        # Handle citation brackets - make them bold (but preserve the brackets)
        text = re.sub(r'\[(\d+)\]', r'<b>[\1]</b>', text)
        
        # Protect our markdown-generated HTML tags before escaping
        protected_tags = []
        tag_index = 0
        
        def protect_tags(match):
            nonlocal tag_index
            tag = match.group(0)
            placeholder = f"__PROTECTED_TAG_{tag_index}__"
            protected_tags.append((placeholder, tag))
            tag_index += 1
            return placeholder
        
        # Protect markdown-generated HTML tags (b, i, font, closing tags)
        text = re.sub(r'<(/?)(b|i|font)[^>]*>', protect_tags, text, flags=re.IGNORECASE)
        
        # Now escape remaining < and >
        text = text.replace('<', '&lt;')
        text = text.replace('>', '&gt;')
        
        # Escape ampersands (but not already escaped entities)
        text = re.sub(r'&(?!amp;|lt;|gt;|quot;|apos;|nbsp;|#[0-9]+;|__PROTECTED_TAG_\d+__)', '&amp;', text)
        
        # Restore protected HTML tags
        for placeholder, html_tag in reversed(protected_tags):
            text = text.replace(placeholder, html_tag)
        
        return text
    
    def generate_pdf_from_markdown_file(self, markdown_file: str, output_file: Optional[str] = None) -> str:
        """
        Generate PDF from an existing Markdown file.
        
        Args:
            markdown_file: Path to the Markdown file (absolute or relative)
            output_file: Optional output PDF filename (default: same as markdown_file but .pdf)
            
        Returns:
            Success message with file path
        """
        try:
            # Normalize the markdown file path
            if not os.path.isabs(markdown_file):
                markdown_file = os.path.abspath(markdown_file)
            
            # Validate input file exists
            if not os.path.exists(markdown_file):
                error_msg = f"Markdown file not found: {markdown_file}"
                print(f"ERROR: {error_msg}")
                return error_msg
            
            # Read markdown file with encoding fallback
            markdown_content = self._read_file_with_fallback(markdown_file)
            
            # Validate content is not empty
            if not markdown_content or len(markdown_content.strip()) < 10:
                error_msg = f"Markdown file is empty or too short: {markdown_file}"
                print(f"ERROR: {error_msg}")
                return error_msg
            
            # Determine output filename
            if not output_file:
                # Remove .md extension and add .pdf
                if markdown_file.endswith('.md'):
                    output_file = markdown_file[:-3] + '.pdf'
                else:
                    output_file = markdown_file + '.pdf'
            else:
                # Normalize output file path to absolute
                if not os.path.isabs(output_file):
                    output_file = os.path.abspath(output_file)
            
            # Generate PDF
            result = self.markdown_to_pdf(markdown_content, output_file)
            
            # Verify PDF was created
            if os.path.exists(output_file):
                return result
            else:
                # Try to find PDF in current directory as fallback
                pdf_filename = os.path.basename(output_file)
                if os.path.exists(pdf_filename):
                    return f"PDF file successfully created: {os.path.abspath(pdf_filename)}"
                else:
                    return f"PDF generation may have failed. Expected at: {output_file}"
        
        except Exception as e:
            error_msg = f"Error reading markdown file or generating PDF: {str(e)}"
            print(f"ERROR: {error_msg}")
            traceback.print_exc()
            return error_msg
