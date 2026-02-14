import os
import pypandoc
from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
import uuid
import shutil

app = FastAPI()

# 允许跨域
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 创建针对当前文件的基本目录
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# 创建临时目录
TEMP_DIR = os.path.join(BASE_DIR, "temp")
if not os.path.exists(TEMP_DIR):
    os.makedirs(TEMP_DIR)

# 确保 pandoc 已安装（如果之前没有下载成功，这里会尝试使用系统路径）
try:
    pypandoc.get_pandoc_version()
except OSError:
    # 如果找不到 pandoc，尝试下载
    print("Pandoc not found. Attempting to download...")
    try:
        pypandoc.download_pandoc()
    except Exception as e:
        print(f"Failed to download pandoc: {e}")
        print("Please install pandoc manually or check your network connection.")

@app.post("/convert")
async def convert_md_to_word(
    md_content: str = Form(None),
    file: UploadFile = File(None)
):
    content = ""
    if file:
        content = (await file.read()).decode("utf-8")
    elif md_content:
        content = md_content
    else:
        raise HTTPException(status_code=400, detail="No content provided")

    file_id = str(uuid.uuid4())
    md_path = os.path.join(TEMP_DIR, f"{file_id}.md")
    docx_path = os.path.join(TEMP_DIR, f"{file_id}.docx")

    # 写入临时 md 文件
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(content)

    try:
        # 使用 pandoc 转换
        # --mathjax 选项通常用于 html，但转 docx 时 pandoc 会自动处理公式为 native Office Math
        pypandoc.convert_file(
            md_path, 
            'docx', 
            outputfile=docx_path,
            extra_args=['--standalone']
        )
        
        return FileResponse(
            docx_path, 
            filename="converted.docx",
            media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        # 清理临时 md 文件，docx 文件会在响应后保留一段时间或者由 FileResponse 处理
        # 注意：FileResponse 不会自动删除文件，通常需要后台任务或定期清理
        if os.path.exists(md_path):
            os.remove(md_path)

@app.get("/", response_class=HTMLResponse)
async def read_index():
    index_path = os.path.join(BASE_DIR, "static", "index.html")
    with open(index_path, "r", encoding="utf-8") as f:
        return f.read()

# 挂载静态文件
static_dir = os.path.join(BASE_DIR, "static")
if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
