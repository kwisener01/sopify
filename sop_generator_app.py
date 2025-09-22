import streamlit as st
import openai
import tempfile
import os
from fpdf import FPDF
from datetime import datetime
import io
import base64
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN

# Configure the page
st.set_page_config(
    page_title="SOPify - AI SOP Generator",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS for better styling
st.markdown("""
<style>
    .main-header {
        text-align: center;
        padding: 2rem 0;
        background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
        color: white;
        border-radius: 10px;
        margin-bottom: 2rem;
    }
    .feature-box {
        background: #f8f9fa;
        padding: 1.5rem;
        border-radius: 10px;
        border-left: 5px solid #667eea;
        margin: 1rem 0;
    }
    .step-number {
        background: #667eea;
        color: white;
        border-radius: 50%;
        width: 30px;
        height: 30px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        margin-right: 10px;
    }
</style>
""", unsafe_allow_html=True)

# Header
st.markdown("""
<div class="main-header">
    <h1>📋 SOPify</h1>
    <p>Turn any video or audio into a step-by-step Standard Operating Procedure</p>
</div>
""", unsafe_allow_html=True)

# Sidebar configuration
with st.sidebar:
    st.header("⚙️ Configuration")
    
    # API Keys
    st.subheader("API Keys")
    
    # Try to get keys from secrets first
    try:
        openai_api_key = st.secrets["OPENAI_API_KEY"]
        anthropic_api_key = st.secrets["ANTHROPIC_API_KEY"]
        st.success("✅ API Keys loaded from secrets")
    except:
        # Fall back to manual input if secrets not available
        openai_api_key = st.text_input("OpenAI API Key", type="password", help="Required for Whisper transcription")
        anthropic_api_key = st.text_input("Anthropic API Key", type="password", help="Required for SOP generation")
        
        if not openai_api_key or not anthropic_api_key:
            st.warning("⚠️ Please add your API keys to get started")
        else:
            st.success("✅ API Keys entered manually")
    
    st.markdown("---")
    
    # SOP Settings
    st.subheader("SOP Settings")
    
    claude_model = st.selectbox(
        "Claude Model",
        ["claude-sonnet-4-20250514", "claude-3-7-sonnet-20250224", "claude-3-5-sonnet-20241022"],
        help="Choose the Claude model version"
    )
    
    sop_style = st.selectbox(
        "SOP Style",
        ["Standard Business", "Technical Manual", "Training Guide", "Quick Reference"],
        help="Choose the style and tone for your SOP"
    )
    
    detail_level = st.selectbox(
        "Detail Level",
        ["High (Very Detailed)", "Medium (Balanced)", "Low (Brief)"],
        index=1
    )
    
    include_timestamps = st.checkbox("Include timestamps from audio", value=False)

# Main content area
col1, col2 = st.columns([2, 1])

with col1:
    st.header("🎥 Upload Your Content")
    
    # File upload
    uploaded_file = st.file_uploader(
        "Choose an audio or video file",
        type=['mp3', 'mp4', 'wav', 'm4a', 'flac', 'webm'],
        help="Supported formats: MP3, MP4, WAV, M4A, FLAC, WebM"
    )
    
    if uploaded_file is not None:
        st.success(f"✅ File uploaded: {uploaded_file.name}")
        
        # File details
        file_size = len(uploaded_file.getvalue()) / (1024 * 1024)  # MB
        st.info(f"📁 File size: {file_size:.1f} MB")
        
        if file_size > 25:
            st.warning("⚠️ File is larger than 25MB. Consider splitting it into smaller chunks for better processing.")

with col2:
    st.header("📊 Process Stats")
    
    # Placeholder for processing stats
    if 'processing_stats' not in st.session_state:
        st.session_state.processing_stats = {
            'transcription_time': 0,
            'sop_generation_time': 0,
            'total_steps': 0,
            'word_count': 0
        }
    
    stats = st.session_state.processing_stats
    st.metric("Transcription Time", f"{stats['transcription_time']:.1f}s")
    st.metric("SOP Generation Time", f"{stats['sop_generation_time']:.1f}s")
    st.metric("Generated Steps", stats['total_steps'])
    st.metric("Word Count", stats['word_count'])

# Processing section
if uploaded_file is not None:
    st.header("🚀 Generate SOP")
    
    if st.button("🎯 Create SOP", type="primary", use_container_width=True):
        if not openai_api_key:
            st.error("❌ Please provide your OpenAI API key in the sidebar")
        elif not anthropic_api_key:
            st.error("❌ Please provide your Anthropic API key in the sidebar")
        else:
            # Processing pipeline
            with st.spinner("🎧 Transcribing audio..."):
                try:
                    # Initialize OpenAI client
                    openai.api_key = openai_api_key
                    
                    # Save uploaded file temporarily
                    with tempfile.NamedTemporaryFile(delete=False, suffix=f".{uploaded_file.name.split('.')[-1]}") as tmp_file:
                        tmp_file.write(uploaded_file.getvalue())
                        tmp_file_path = tmp_file.name
                    
                    # Transcribe using Whisper
                    start_time = datetime.now()
                    
                    with open(tmp_file_path, "rb") as audio_file:
                        transcript_response = openai.Audio.transcribe(
                            model="whisper-1",
                            file=audio_file,
                            response_format="text"
                        )
                    
                    transcript = transcript_response
                    transcription_time = (datetime.now() - start_time).total_seconds()
                    
                    # Clean up temp file
                    os.unlink(tmp_file_path)
                    
                    st.success(f"✅ Transcription completed in {transcription_time:.1f} seconds")
                    
                    # Show transcript preview
                    with st.expander("📝 View Transcript"):
                        st.text_area("Transcript", transcript, height=200)
                    
                except Exception as e:
                    st.error(f"❌ Transcription failed: {str(e)}")
                    st.stop()
            
            # Generate SOP
            with st.spinner("🤖 Generating SOP..."):
                try:
                    start_time = datetime.now()
                    
                    # Prepare prompt based on settings
                    style_instructions = {
                        "Standard Business": "Use professional business language with clear, actionable steps",
                        "Technical Manual": "Use technical terminology with detailed explanations and prerequisites",
                        "Training Guide": "Use educational language suitable for new employees or trainees",
                        "Quick Reference": "Use concise, bullet-point format for quick reference"
                    }
                    
                    detail_instructions = {
                        "High (Very Detailed)": "Include detailed explanations, potential issues, and troubleshooting tips",
                        "Medium (Balanced)": "Include necessary details with moderate explanations",
                        "Low (Brief)": "Keep steps concise and to the point"
                    }
                    
                    sop_prompt = f"""
                    Convert the following transcript into a comprehensive Standard Operating Procedure (SOP).
                    
                    Style: {style_instructions[sop_style]}
                    Detail Level: {detail_instructions[detail_level]}
                    
                    Requirements:
                    1. Create a clear title for the SOP
                    2. Include an overview/purpose section
                    3. List any prerequisites or requirements
                    4. Break down the process into numbered steps
                    5. Include any safety considerations or warnings
                    6. Add a conclusion or summary
                    
                    Format the output as a structured document with:
                    - Clear headings
                    - Numbered steps
                    - Bullet points for sub-steps
                    - Bold text for important items
                    
                    Transcript:
                    {transcript}
                    
                    Generate a professional SOP document:
                    """
                    
                    # Call Anthropic API using requests (more reliable)
                    import requests
                    
                    response = requests.post(
                        "https://api.anthropic.com/v1/messages",
                        headers={
                            "Content-Type": "application/json",
                            "x-api-key": anthropic_api_key,
                            "anthropic-version": "2023-06-01"
                        },
                        json={
                            "model": claude_model,
                            "max_tokens": 4000,
                            "messages": [
                                {"role": "user", "content": sop_prompt}
                            ]
                        }
                    )
                    
                    if response.status_code == 200:
                        sop_content = response.json()["content"][0]["text"]
                        generation_time = (datetime.now() - start_time).total_seconds()
                        
                        # Update stats
                        st.session_state.processing_stats.update({
                            'transcription_time': transcription_time,
                            'sop_generation_time': generation_time,
                            'total_steps': len([line for line in sop_content.split('\n') if line.strip().startswith(tuple('123456789'))]),
                            'word_count': len(sop_content.split())
                        })
                        
                        st.success(f"✅ SOP generated in {generation_time:.1f} seconds")
                        
                    else:
                        st.error(f"❌ SOP generation failed: {response.status_code} - {response.text}")
                        st.stop()
                    
                except Exception as e:
                    st.error(f"❌ SOP generation failed: {str(e)}")
                    st.stop()
            
            # Display generated SOP
            st.header("📋 Generated SOP")
            st.markdown(sop_content)
            
            # Download options
            st.header("📥 Download Options")
            
            col1, col2, col3, col4 = st.columns(4)
            
            with col1:
                # Markdown download
                st.download_button(
                    label="📄 Download as Markdown",
                    data=sop_content,
                    file_name=f"SOP_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md",
                    mime="text/markdown"
                )
            
            with col2:
                # PDF download - only create when button is clicked
                def create_pdf(content):
                    pdf = FPDF()
                    pdf.add_page()
                    pdf.set_font("Arial", size=12)
                    
                    # Add title
                    pdf.set_font("Arial", 'B', 16)
                    pdf.cell(0, 10, "Standard Operating Procedure", ln=True, align='C')
                    pdf.ln(10)
                    
                    # Add content
                    pdf.set_font("Arial", size=10)
                    lines = content.split('\n')
                    for line in lines:
                        if line.strip():
                            # Handle encoding issues and long lines
                            try:
                                # Clean and truncate long lines
                                clean_line = line.encode('latin-1', 'replace').decode('latin-1')
                                if len(clean_line) > 90:
                                    # Split long lines
                                    words = clean_line.split(' ')
                                    current_line = ""
                                    for word in words:
                                        if len(current_line + word) < 90:
                                            current_line += word + " "
                                        else:
                                            if current_line:
                                                pdf.cell(0, 6, current_line.strip(), ln=True)
                                            current_line = word + " "
                                    if current_line:
                                        pdf.cell(0, 6, current_line.strip(), ln=True)
                                else:
                                    pdf.cell(0, 6, clean_line, ln=True)
                            except:
                                # Fallback for problematic characters
                                safe_line = line.encode('ascii', 'replace').decode('ascii')
                                pdf.cell(0, 6, safe_line[:90], ln=True)
                    
                    # Return bytes properly for different FPDF versions
                    try:
                        # Try the new way first (FPDF2)
                        pdf_output = pdf.output()
                        if isinstance(pdf_output, bytearray):
                            return bytes(pdf_output)
                        elif isinstance(pdf_output, bytes):
                            return pdf_output
                        elif isinstance(pdf_output, str):
                            return pdf_output.encode('latin-1')
                        else:
                            return pdf_output
                    except TypeError:
                        # Fallback for older FPDF versions
                        try:
                            return pdf.output(dest='S').encode('latin-1')
                        except:
                            # Last resort fallback
                            return pdf.output().encode('latin-1') if isinstance(pdf.output(), str) else pdf.output()
                
                # Create PDF data only when this section is rendered
                try:
                    pdf_data = create_pdf(sop_content)
                    
                    st.download_button(
                        label="📊 Download as PDF",
                        data=pdf_data,
                        file_name=f"SOP_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf",
                        mime="application/pdf"
                    )
                except Exception as e:
                    st.error(f"PDF generation error: {str(e)}")
                    st.info("Try downloading as Markdown or TXT instead")
            
            with col3:
                # PowerPoint download
                def create_powerpoint(content):
                    prs = Presentation()
                    
                    # Title slide
                    title_slide_layout = prs.slide_layouts[0]
                    slide = prs.slides.add_slide(title_slide_layout)
                    title = slide.shapes.title
                    subtitle = slide.placeholders[1]
                    
                    title.text = "Standard Operating Procedure"
                    subtitle.text = f"Generated on {datetime.now().strftime('%B %d, %Y')}"
                    
                    # Parse content into sections
                    lines = content.split('\n')
                    current_section = ""
                    current_content = []
                    
                    for line in lines:
                        line = line.strip()
                        if not line:
                            continue
                            
                        # Check if this is a heading (starts with #, ##, etc.)
                        if line.startswith('#'):
                            # Save previous section
                            if current_section and current_content:
                                add_content_slide(prs, current_section, current_content)
                            
                            # Start new section
                            current_section = line.replace('#', '').strip()
                            current_content = []
                        else:
                            current_content.append(line)
                    
                    # Add final section
                    if current_section and current_content:
                        add_content_slide(prs, current_section, current_content)
                    
                    # If no sections found, create a single content slide
                    if len(prs.slides) == 1:
                        add_content_slide(prs, "Standard Operating Procedure", lines[:15])
                    
                    # Save to bytes
                    ppt_io = io.BytesIO()
                    prs.save(ppt_io)
                    ppt_io.seek(0)
                    return ppt_io.getvalue()
                
                def add_content_slide(prs, title_text, content_lines):
                    # Use bullet slide layout
                    bullet_slide_layout = prs.slide_layouts[1]
                    slide = prs.slides.add_slide(bullet_slide_layout)
                    
                    # Set title
                    title = slide.shapes.title
                    title.text = title_text
                    
                    # Add content
                    body_shape = slide.placeholders[1]
                    tf = body_shape.text_frame
                    tf.clear()
                    
                    # Add up to 8 lines per slide to avoid overcrowding
                    for i, line in enumerate(content_lines[:8]):
                        if line.strip():
                            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
                            p.text = line.strip()
                            p.level = 0 if not line.startswith(('  ', '\t')) else 1
                    
                    # If there are more lines, create additional slides
                    if len(content_lines) > 8:
                        remaining_lines = content_lines[8:]
                        add_content_slide(prs, f"{title_text} (continued)", remaining_lines)
                
                try:
                    ppt_data = create_powerpoint(sop_content)
                    
                    st.download_button(
                        label="🎯 Download as PowerPoint",
                        data=ppt_data,
                        file_name=f"SOP_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pptx",
                        mime="application/vnd.openxmlformats-officedocument.presentationml.presentation"
                    )
                except Exception as e:
                    st.error(f"PowerPoint generation error: {str(e)}")
                    st.info("Try downloading as Markdown or TXT instead")
            
            with col4:
                # TXT download
                st.download_button(
                    label="📝 Download as TXT",
                    data=sop_content,
                    file_name=f"SOP_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
                    mime="text/plain"
                )
            
            # Start New button
            st.markdown("---")
            col_center = st.columns([1, 2, 1])[1]
            with col_center:
                if st.button("🔄 Start New SOP", type="secondary", use_container_width=True):
                    # Clear all session state
                    for key in list(st.session_state.keys()):
                        del st.session_state[key]
                    st.rerun()

# How it works section
st.markdown("---")
st.header("🔍 How It Works")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.markdown("""
    <div class="feature-box">
        <span class="step-number">1</span>
        <strong>Upload</strong><br>
        Upload your audio or video file containing the process you want to document
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown("""
    <div class="feature-box">
        <span class="step-number">2</span>
        <strong>Transcribe</strong><br>
        AI transcribes your content using OpenAI's Whisper technology
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown("""
    <div class="feature-box">
        <span class="step-number">3</span>
        <strong>Structure</strong><br>
        AI analyzes the transcript and creates a structured SOP with clear steps
    </div>
    """, unsafe_allow_html=True)

with col4:
    st.markdown("""
    <div class="feature-box">
        <span class="step-number">4</span>
        <strong>Download</strong><br>
        Get your professional SOP in PDF, PowerPoint, Markdown, or TXT format
    </div>
    """, unsafe_allow_html=True)

# Footer
st.markdown("---")
st.markdown("""
<div style="text-align: center; color: #666; padding: 2rem 0;">
    <p>Made with ❤️ for teams who need better documentation</p>
    <p><small>Powered by OpenAI Whisper & Anthropic Claude</small></p>
</div>
""", unsafe_allow_html=True)
