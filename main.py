import os
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from Md_to_word.main import app as md_app
from BibTex_from_dblp.app import app as bib_app

app = FastAPI(title="UAC 313 Portal")

# 挂载子应用
app.mount("/md_to_word", md_app)
app.mount("/bib_fetch", bib_app)

@app.get("/", response_class=HTMLResponse)
async def read_portal():
    html_content = """
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>UAC 313 工具箱</title>
        <script src="https://cdn.tailwindcss.com"></script>
        <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
        <style>
            @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;600;800&display=swap');
            
            body {
                font-family: 'Inter', sans-serif;
                background-color: #f3f4f6;
                overflow-x: hidden;
            }

            /* 动态背景动画 */
            .bg-animation {
                position: fixed;
                top: 0;
                left: 0;
                width: 100%;
                height: 100%;
                z-index: -1;
                background: linear-gradient(-45deg, #ee7752, #e73c7e, #23a6d5, #23d5ab);
                background-size: 400% 400%;
                animation: gradientBG 15s ease infinite;
                opacity: 0.1;
            }

            @keyframes gradientBG {
                0% { background-position: 0% 50%; }
                50% { background-position: 100% 50%; }
                100% { background-position: 0% 50%; }
            }

            /* 漂浮的圆形装饰 */
            .circle {
                position: absolute;
                border-radius: 50%;
                background: rgba(255, 255, 255, 0.4);
                animation: float 20s infinite linear;
                z-index: -1;
            }
            .circle:nth-child(1) { width: 120px; height: 120px; left: 10%; top: 20%; animation-duration: 25s; }
            .circle:nth-child(2) { width: 80px; height: 80px; right: 15%; top: 10%; animation-duration: 30s; }
            .circle:nth-child(3) { width: 150px; height: 150px; left: 20%; bottom: 15%; animation-duration: 35s; }
            
            @keyframes float {
                0% { transform: translateY(0) rotate(0deg); opacity: 0.8; }
                50% { transform: translateY(-20px) rotate(180deg); opacity: 0.5; }
                100% { transform: translateY(0) rotate(360deg); opacity: 0.8; }
            }

            .glass {
                background: rgba(255, 255, 255, 0.7);
                backdrop-filter: blur(12px);
                border: 1px solid rgba(255, 255, 255, 0.5);
                box-shadow: 0 8px 32px 0 rgba(31, 38, 135, 0.07);
            }
            
            .card-hover {
                transition: all 0.4s cubic-bezier(0.175, 0.885, 0.32, 1.275);
            }
            .card-hover:hover {
                transform: translateY(-8px) scale(1.02);
                box-shadow: 0 20px 40px rgba(0,0,0,0.12);
                background: rgba(255, 255, 255, 0.9);
            }

            .nav-link {
                position: relative;
            }
            .nav-link::after {
                content: '';
                position: absolute;
                width: 0;
                height: 2px;
                bottom: -4px;
                left: 0;
                background-color: #4f46e5;
                transition: width 0.3s;
            }
            .nav-link:hover::after {
                width: 100%;
            }

            /* 弹窗动画 */
            @keyframes modalFadeIn {
                from { opacity: 0; transform: scale(0.95) translateY(-20px); }
                to { opacity: 1; transform: scale(1) translateY(0); }
            }
            .modal-animate {
                animation: modalFadeIn 0.3s cubic-bezier(0.16, 1, 0.3, 1) forwards;
            }
        </style>
    </head>
    <body class="flex flex-col min-h-screen">
        <!-- 弹窗组件 -->
        <div id="docModal" class="fixed inset-0 z-[100] hidden flex items-center justify-center p-4">
            <!-- 遮罩层 -->
            <div class="absolute inset-0 bg-gray-900/60 backdrop-blur-md transition-opacity duration-300" onclick="closeModal()"></div>
            <!-- 内容盒 -->
            <div class="glass modal-animate relative max-w-4xl w-full max-h-[85vh] overflow-y-auto rounded-3xl shadow-2xl border border-white/60 bg-white/80">
                
                <!-- 头部 -->
                <div class="sticky top-0 z-10 glass border-b border-gray-200/50 px-8 py-6 flex justify-between items-center bg-white/50 backdrop-blur-xl">
                    <h2 class="text-3xl font-extrabold text-gray-800 flex items-center gap-3">
                        <div class="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white shadow-lg shadow-indigo-200">
                            <i class="fa-solid fa-book-open text-lg"></i>
                        </div>
                        使用指南
                    </h2>
                    <button onclick="closeModal()" class="w-10 h-10 flex items-center justify-center rounded-full hover:bg-red-50 hover:text-red-500 text-gray-400 transition-all duration-200 group">
                        <i class="fa-solid fa-xmark text-xl group-hover:rotate-90 transition-transform"></i>
                    </button>
                </div>

                <div class="p-8 space-y-10">
                    <!-- Md 转 Word -->
                    <section class="relative">
                        <div class="absolute -left-4 top-0 bottom-0 w-1 bg-gradient-to-b from-indigo-400 to-transparent rounded-full opacity-50"></div>
                        <div class="flex items-center gap-4 mb-6">
                            <h3 class="text-2xl font-bold text-gray-800">
                                Md 转 Word 工具
                            </h3>
                            <span class="px-3 py-1 rounded-full bg-indigo-50 text-indigo-600 text-xs font-bold uppercase tracking-wide border border-indigo-100">Markdown Editor</span>
                        </div>
                        
                        <p class="text-lg text-gray-600 mb-6 leading-relaxed">
                            专业级 Markdown 在线编辑器，专为学术写作与文档转换打造。支持实时预览与一键导出。
                        </p>

                        <div class="grid md:grid-cols-2 gap-6">
                            <div class="bg-indigo-50/50 rounded-2xl p-6 border border-indigo-100/50 hover:border-indigo-200 transition-colors">
                                <h4 class="font-bold text-indigo-800 mb-4 flex items-center gap-2 text-lg">
                                    <i class="fa-regular fa-lightbulb"></i> 核心功能
                                </h4>
                                <ul class="space-y-3 text-gray-700">
                                    <li class="flex items-start gap-3">
                                        <i class="fa-solid fa-check text-indigo-500 mt-1.5 text-sm"></i>
                                        <span>支持拖拽上传 <code class="bg-white px-1.5 py-0.5 rounded border border-indigo-100 text-indigo-600 font-mono text-sm">.md</code> 文件</span>
                                    </li>
                                    <li class="flex items-start gap-3">
                                        <i class="fa-solid fa-check text-indigo-500 mt-1.5 text-sm"></i>
                                        <span>左右分栏实时预览，所见即所得</span>
                                    </li>
                                    <li class="flex items-start gap-3">
                                        <i class="fa-solid fa-check text-indigo-500 mt-1.5 text-sm"></i>
                                        <span>导出标准 Word 文档，格式完美保留</span>
                                    </li>
                                </ul>
                            </div>

                            <div class="bg-amber-50/50 rounded-2xl p-6 border border-amber-100/50 hover:border-amber-200 transition-colors">
                                <h4 class="font-bold text-amber-800 mb-4 flex items-center gap-2 text-lg">
                                    <i class="fa-solid fa-triangle-exclamation"></i> 特别注意
                                </h4>
                                <div class="space-y-4 text-gray-700">
                                    <div>
                                        <p class="font-semibold text-amber-700 mb-1">公式支持</p>
                                        <p class="text-sm">完美支持 LaTeX 数学公式，例如 <span class="font-mono bg-white px-1 rounded text-amber-600">$E=mc^2$</span>。</p>
                                    </div>
                                    <div>
                                        <p class="font-semibold text-amber-700 mb-1">兼容性</p>
                                        <p class="text-sm">复杂的 HTML 自定义标签在 Word 导出中可能无法完全还原。</p>
                                    </div>
                                </div>
                            </div>
                        </div>
                    </section>

                    <!-- 分割线 -->
                    <hr class="border-gray-100">

                    <!-- 论文 Bib 获取 -->
                    <section class="relative">
                        <div class="absolute -left-4 top-0 bottom-0 w-1 bg-gradient-to-b from-purple-400 to-transparent rounded-full opacity-50"></div>
                        <div class="flex items-center gap-4 mb-6">
                            <h3 class="text-2xl font-bold text-gray-800">
                                论文 Bib 获取工具
                            </h3>
                            <span class="px-3 py-1 rounded-full bg-purple-50 text-purple-600 text-xs font-bold uppercase tracking-wide border border-purple-100">BibTeX Fetcher</span>
                        </div>
                        
                        <p class="text-lg text-gray-600 mb-6 leading-relaxed">
                            基于 DBLP 数据库的智能文献管理助手，批量生成标准 BibTeX 引用格式。
                        </p>

                        <div class="grid md:grid-cols-2 gap-6">
                            <div class="bg-purple-50/50 rounded-2xl p-6 border border-purple-100/50 hover:border-purple-200 transition-colors">
                                <h4 class="font-bold text-purple-800 mb-4 flex items-center gap-2 text-lg">
                                    <i class="fa-solid fa-wand-magic-sparkles"></i> 操作指南
                                </h4>
                                <ol class="space-y-3 text-gray-700 list-decimal list-inside marker:text-purple-500 marker:font-bold">
                                    <li>在输入框每行输入一个论文标题</li>
                                    <li>设置期望的返回结果数量</li>
                                    <li>点击搜索，系统自动匹配最佳结果</li>
                                    <li>一键复制或批量下载 <code class="bg-white px-1.5 py-0.5 rounded border border-purple-100 text-purple-600 font-mono text-sm">.bib</code> 文件</li>
                                </ol>
                            </div>

                            <div class="bg-blue-50/50 rounded-2xl p-6 border border-blue-100/50 hover:border-blue-200 transition-colors">
                                <h4 class="font-bold text-blue-800 mb-4 flex items-center gap-2 text-lg">
                                    <i class="fa-solid fa-circle-info"></i> 使用技巧
                                </h4>
                                <ul class="space-y-3 text-gray-700">
                                    <li class="flex items-start gap-3">
                                        <i class="fa-solid fa-bolt text-blue-500 mt-1.5 text-sm"></i>
                                        <span>关键词越准确，匹配结果越精准</span>
                                    </li>
                                    <li class="flex items-start gap-3">
                                        <i class="fa-solid fa-network-wired text-blue-500 mt-1.5 text-sm"></i>
                                        <span>如遇连接问题，请检查网络代理设置</span>
                                    </li>
                                </ul>
                            </div>
                        </div>
                    </section>

                    <!-- 页脚信息 -->
                    <div class="pt-8 text-center">
                        <p class="text-gray-400 italic font-medium">
                            Designed for Researcher Efficiency · UAC 313 Lab
                        </p>
                    </div>
                </div>
            </div>
        </div>

        <!-- 动态背景层 -->
        <div class="bg-animation"></div>
        <div class="circle"></div>
        <div class="circle"></div>
        <div class="circle"></div>

        <!-- 顶部导航栏 -->
        <nav class="glass sticky top-0 z-50">
            <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
                <div class="flex justify-between h-16 items-center">
                    <div class="flex items-center gap-2">
                        <div class="w-8 h-8 bg-indigo-600 rounded-lg flex items-center justify-center text-white font-bold transform rotate-3 hover:rotate-0 transition-transform cursor-pointer">
                            <i class="fa-solid fa-cube"></i>
                        </div>
                        <span class="font-bold text-xl text-gray-800 tracking-tight">UAC Toolbox</span>
                    </div>
                    <div class="hidden md:flex space-x-8 text-sm font-medium text-gray-600">
                        <a href="#" class="nav-link hover:text-indigo-600 transition-colors">首页</a>
                        <a href="javascript:void(0)" onclick="openModal()" class="nav-link hover:text-indigo-600 transition-colors">文档</a>
                        <a href="#" class="nav-link hover:text-indigo-600 transition-colors">关于</a>
                        <a href="https://github.com" target="_blank" class="text-gray-400 hover:text-gray-900 transition-colors">
                            <i class="fa-brands fa-github text-lg"></i>
                        </a>
                    </div>
                </div>
            </div>
        </nav>

        <!-- 主内容区 -->
        <main class="flex-grow flex items-center justify-center p-6 relative">
            <div class="max-w-5xl w-full">
                
                <!-- Hero 区域 -->
                <div class="text-center mb-16 relative">
                    <div class="inline-block p-2 px-4 rounded-full bg-indigo-50 border border-indigo-100 text-indigo-600 text-xs font-semibold mb-6 animate-bounce">
                        ✨ 新功能：支持 DBLP和Google Scholar 批量检索
                    </div>
                    <h1 class="text-5xl md:text-6xl font-extrabold text-gray-900 mb-6 tracking-tight leading-tight">
                        UAC <span class="text-transparent bg-clip-text bg-gradient-to-r from-indigo-600 to-purple-600">313</span> 工具箱
                    </h1>
                    <p class="text-xl text-gray-600 max-w-2xl mx-auto leading-relaxed">
                        您的学术科研与文档处理一站式助手。集成 Markdown 高效转换与文献引用自动化管理，让科研工作更专注。
                    </p>
                </div>

                <!-- 功能卡片区 -->
                <div class="grid md:grid-cols-2 gap-8 px-4">
                    <!-- MD to Word Card -->
                    <a href="/md_to_word/" class="glass rounded-3xl p-8 flex flex-col items-center text-center group card-hover border-t-4 border-indigo-500 relative overflow-hidden">
                        <div class="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
                            <i class="fa-solid fa-file-word text-9xl text-indigo-600 transform rotate-12 translate-x-4 -translate-y-4"></i>
                        </div>
                        <div class="w-20 h-20 bg-gradient-to-br from-indigo-500 to-blue-600 rounded-2xl flex items-center justify-center mb-6 shadow-lg shadow-indigo-200 group-hover:scale-110 transition-transform duration-300">
                            <i class="fa-solid fa-pen-nib text-3xl text-white"></i>
                        </div>
                        <h2 class="text-2xl font-bold text-gray-800 mb-3 group-hover:text-indigo-600 transition-colors">Md 转 Word</h2>
                        <p class="text-gray-500 mb-8 flex-1 leading-relaxed">
                            专业级 Markdown 编辑器。支持 LaTeX 公式渲染、实时预览，一键导出完美格式的 Word 文档。
                        </p>
                        <span class="inline-flex items-center px-6 py-2 rounded-full bg-indigo-50 text-indigo-600 font-semibold group-hover:bg-indigo-600 group-hover:text-white transition-all">
                            开始使用 <i class="fa-solid fa-arrow-right ml-2 group-hover:translate-x-1 transition-transform"></i>
                        </span>
                    </a>

                    <!-- BibTeX Card -->
                    <a href="/bib_fetch/" class="glass rounded-3xl p-8 flex flex-col items-center text-center group card-hover border-t-4 border-purple-500 relative overflow-hidden">
                        <div class="absolute top-0 right-0 p-4 opacity-10 group-hover:opacity-20 transition-opacity">
                            <i class="fa-solid fa-book-bookmark text-9xl text-purple-600 transform -rotate-12 translate-x-4 -translate-y-4"></i>
                        </div>
                        <div class="w-20 h-20 bg-gradient-to-br from-purple-500 to-pink-600 rounded-2xl flex items-center justify-center mb-6 shadow-lg shadow-purple-200 group-hover:scale-110 transition-transform duration-300">
                            <i class="fa-solid fa-graduation-cap text-3xl text-white"></i>
                        </div>
                        <h2 class="text-2xl font-bold text-gray-800 mb-3 group-hover:text-purple-600 transition-colors">论文 Bib 获取</h2>
                        <p class="text-gray-500 mb-8 flex-1 leading-relaxed">
                            基于 DBLP 的智能文献检索工具。批量获取论文 BibTeX 引用，自动补全作者与年份信息。
                        </p>
                        <span class="inline-flex items-center px-6 py-2 rounded-full bg-purple-50 text-purple-600 font-semibold group-hover:bg-purple-600 group-hover:text-white transition-all">
                            立即获取 <i class="fa-solid fa-arrow-right ml-2 group-hover:translate-x-1 transition-transform"></i>
                        </span>
                    </a>
                </div>
                
                <!-- 底部统计栏 (装饰用) -->
                <div class="mt-16 grid grid-cols-3 gap-4 text-center glass rounded-2xl p-6 mx-4">
                    <div>
                        <div class="text-2xl font-bold text-gray-800">FastAPI</div>
                        <div class="text-xs text-gray-500 uppercase tracking-wide">后端驱动</div>
                    </div>
                    <div class="border-l border-r border-gray-200">
                        <div class="text-2xl font-bold text-gray-800">Pandoc</div>
                        <div class="text-xs text-gray-500 uppercase tracking-wide">转换引擎</div>
                    </div>
                    <div>
                        <div class="text-2xl font-bold text-gray-800">DBLP</div>
                        <div class="text-xs text-gray-500 uppercase tracking-wide">数据来源</div>
                    </div>
                </div>

            </div>
        </main>

        <footer class="glass mt-auto border-t border-gray-200">
            <div class="max-w-7xl mx-auto py-6 px-4 sm:px-6 lg:px-8">
                <p class="text-center text-gray-400 text-sm">
                    &copy; 2026 UAC 313 Lab. All rights reserved. | Built by <a href="https://gpiox.github.io/weichaocai.github.io/" target="_blank" class="text-indigo-500 hover:text-indigo-700 transition-colors font-medium">Weichao Cai</a>
                </p>
            </div>
        </footer>

        <script>
            function openModal() {
                const modal = document.getElementById('docModal');
                modal.classList.remove('hidden');
                document.body.style.overflow = 'hidden'; // 禁止背景滚动
            }

            function closeModal() {
                const modal = document.getElementById('docModal');
                modal.classList.add('hidden');
                document.body.style.overflow = 'auto'; // 恢复背景滚动
            }

            // 监听 ESC 键关闭弹窗
            document.addEventListener('keydown', (e) => {
                if (e.key === 'Escape') closeModal();
            });
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
