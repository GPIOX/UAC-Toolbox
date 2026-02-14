from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel
from typing import List, Optional
import time
import tempfile
import requests
import os
from urllib.parse import urlencode

app = FastAPI(title="DBLP BibTeX Fetcher")

HTTP_PROXY = os.environ.get('HTTP_PROXY', '') # 例如: 'http://127.0.0.1:7890'
HTTPS_PROXY = os.environ.get('HTTPS_PROXY', '') # 例如: 'https://127.0.0.1:7890'
PROXIES = None
if HTTP_PROXY or HTTPS_PROXY:
    PROXIES = {}
    if HTTP_PROXY:
        PROXIES['http'] = HTTP_PROXY
    if HTTPS_PROXY:
        PROXIES['https'] = HTTPS_PROXY

class SearchRequest(BaseModel):
    keywords: List[str]
    max_results: int = 10
    source: str = "dblp"
    api_key: Optional[str] = None

class BibEntry(BaseModel):
    title: str
    authors: str
    year: Optional[str]
    bibtex: str

def get_google_scholar_data(api_key: str, query: str) -> Optional[dict]:
    url = "https://serpapi.com/search.json"
    params = {
        "engine": "google_scholar",
        "q": query,
        "api_key": api_key,
        "num": 1
    }
    
    try:
        response = requests.get(url, params=params, timeout=30, proxies=PROXIES)
        if response.status_code != 200:
            return None
        data = response.json()
        
        if "organic_results" in data and len(data["organic_results"]) > 0:
            result = data["organic_results"][0]
            
            # Extract metadata
            title = result.get("title", "N/A")
            
            # Authors and Year extraction
            pub_info = result.get("publication_info", {})
            summary = pub_info.get("summary", "")
            
            authors = "Unknown"
            year = "N/A"
            
            if summary:
                parts = summary.split(" - ")
                if len(parts) >= 1:
                    authors = parts[0]
                if len(parts) >= 2:
                    import re
                    year_match = re.search(r'\d{4}', parts[1])
                    if year_match:
                        year = year_match.group(0)

            # Fetch BibTeX
            bibtex = ""
            if "inline_links" in result and "serpapi_cite_link" in result["inline_links"]:
                cite_url = result["inline_links"]["serpapi_cite_link"]
                cite_url += f"&api_key={api_key}"
                
                try:
                    cite_response = requests.get(cite_url, timeout=30, proxies=PROXIES)
                    if cite_response.status_code == 200:
                        cite_data = cite_response.json()
                        if "links" in cite_data:
                            for link in cite_data["links"]:
                                if link["name"] == "BibTeX":
                                    bibtex_url = link["link"]
                                    headers = {
                                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                                    }
                                    bib_resp = requests.get(bibtex_url, headers=headers, timeout=30, proxies=PROXIES)
                                    if bib_resp.status_code == 200:
                                        bibtex = bib_resp.text
                                    break
                except Exception:
                    pass

            if bibtex:
                 return {
                    'title': title,
                    'authors': authors,
                    'year': year,
                    'bibtex': bibtex
                 }
    except Exception:
        pass
    return None

def generate_bibtex_simple(title: str, authors: List[str], year: Optional[str], url: Optional[str]) -> str:
    import re
    key_base = re.sub(r'[^a-zA-Z0-9]+', '_', (title or 'entry').lower()).strip('_')
    key_year = year if year and str(year).isdigit() else 'noyear'
    key = f"{key_base[:40]}_{key_year}"
    author_str = ' and '.join([a for a in authors if a]) if authors else 'Unknown'
    lines = []
    lines.append(f"@article{{{key},")
    lines.append(f"  title={{{{ {title} }}}},")
    lines.append(f"  author={{{{ {author_str} }}}},")
    if year:
        lines.append(f"  year={{{{ {year} }}}},")
    if url:
        lines.append(f"  url={{{{ {url} }}}},")
    lines.append("}")
    return "\n".join(lines)

def _dblp_authors(info_authors) -> List[str]:
    names = []
    if isinstance(info_authors, dict) and 'author' in info_authors:
        authors = info_authors['author']
        if isinstance(authors, list):
            for a in authors:
                t = a.get('text') if isinstance(a, dict) else str(a)
                if t:
                    names.append(t)
        elif isinstance(authors, dict):
            t = authors.get('text')
            if t:
                names.append(t)
        else:
            t = str(authors)
            if t:
                names.append(t)
    return names

def _fetch_bibtex_from_info(info: dict) -> Optional[str]:
    urls = []
    u = info.get('url')
    k = info.get('key')
    if u:
        urls.append(u + '.bib' if not u.endswith('.bib') else u)
        urls.append(u + '?view=bibtex')
    if k:
        urls.append(f'https://dblp.org/rec/bibtex/{k}.bib')
        urls.append(f'https://dblp.org/rec/{k}.bib')
    seen = set()
    headers = {'User-Agent': 'Mozilla/5.0'}
    for url in urls:
        if url in seen:
            continue
        seen.add(url)
        try:
            r = requests.get(url, timeout=20, proxies=PROXIES, headers=headers, allow_redirects=True)
            if r.status_code == 200 and r.text.strip().startswith('@'):
                return r.text
        except Exception:
            pass
    return None

def search_dblp(query: str, num_results: int = 10) -> List[dict]:
    results = []
    try:
        params = {'q': query, 'h': num_results, 'f': 0, 'format': 'json'}
        url = 'https://dblp.org/search/publ/api?' + urlencode(params)
        r = requests.get(url, timeout=30, proxies=PROXIES, headers={'User-Agent': 'Mozilla/5.0'})
        if r.status_code != 200:
            return results
        data = r.json()
        hits = data.get('result', {}).get('hits', {}).get('hit', [])
        if isinstance(hits, dict):
            hits = [hits]
        for h in hits[:num_results]:
            info = h.get('info', {})
            title = info.get('title', 'N/A')
            authors = _dblp_authors(info.get('authors'))
            year = str(info.get('year')) if info.get('year') else None
            bibtex = _fetch_bibtex_from_info(info) or generate_bibtex_simple(title, authors, year, info.get('url'))
            results.append({'title': title, 'authors': authors, 'year': year, 'bibtex': bibtex})
    except Exception:
        pass
    return results

@app.post("/api/search")
async def search_papers(request: SearchRequest):
    all_results = []
    for i, keyword in enumerate(request.keywords):
        if request.source == "google_scholar" and request.api_key:
            # Google Scholar logic
            paper = get_google_scholar_data(request.api_key, keyword)
            if paper:
                all_results.append(paper)
        else:
            # DBLP logic
            papers = search_dblp(keyword, request.max_results)
            for paper in papers:
                all_results.append({
                    'title': paper.get('title', 'N/A'),
                    'authors': ', '.join(paper.get('authors', [])) if isinstance(paper.get('authors'), list) else str(paper.get('authors', 'N/A')),
                    'year': str(paper.get('year', 'N/A')),
                    'bibtex': paper.get('bibtex', '')
                })
        
        if i < len(request.keywords) - 1:
            time.sleep(1.0)
    
    if not all_results:
        return {"total": 0, "results": []}
    return {"total": len(all_results), "results": all_results}

@app.get("/api/check-dblp")
async def check_dblp():
    try:
        r = requests.get('https://dblp.org/search/publ/api?q=test&h=1&format=json', timeout=10, proxies=PROXIES)
        ok = r.status_code == 200
        return {"reachable": ok}
    except Exception:
        return {"reachable": False}

@app.get("/api/check-serpapi")
async def check_serpapi():
    try:
        # Check connection to SerpApi base URL
        r = requests.get('https://serpapi.com/', timeout=10, proxies=PROXIES)
        ok = r.status_code == 200
        return {"reachable": ok}
    except Exception:
        return {"reachable": False}

@app.get("/api/check-serpapi-usage")
async def check_serpapi_usage(api_key: str):
    try:
        url = "https://serpapi.com/account"
        params = {"api_key": api_key}
        r = requests.get(url, params=params, timeout=10, proxies=PROXIES)
        if r.status_code == 200:
            return r.json()
        return {"error": "无法获取用量信息"}
    except Exception:
        return {"error": "网络连接错误"}

@app.post("/api/download")
async def download_bibtex(results: List[BibEntry]):
    """下载所有BibTeX为一个文件"""
    bibtex_content = "\n\n".join([entry.bibtex for entry in results])
    
    with tempfile.NamedTemporaryFile(mode='w', delete=False, suffix='.bib', encoding='utf-8') as f:
        f.write(bibtex_content)
        temp_path = f.name
    
    return FileResponse(
        temp_path,
        media_type='application/x-bibtex',
        filename='references.bib',
        background=None
    )

@app.get("/", response_class=HTMLResponse)
async def read_root():
    html_content = """
    <!DOCTYPE html>
    <html lang="zh-CN">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>DBLP BibTeX 批量获取工具</title>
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

            .bibtex-code {
                font-family: 'Menlo', 'Monaco', 'Courier New', monospace;
            }
            
            /* 自定义滚动条 */
            ::-webkit-scrollbar { width: 8px; height: 8px; }
            ::-webkit-scrollbar-track { background: transparent; }
            ::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 4px; }
            ::-webkit-scrollbar-thumb:hover { background: #94a3b8; }
        </style>
    </head>
    <body class="flex flex-col min-h-screen">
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
                        <a href="/" class="flex items-center gap-2 group">
                            <div class="w-8 h-8 bg-indigo-600 rounded-lg flex items-center justify-center text-white font-bold transform group-hover:rotate-12 transition-transform cursor-pointer">
                                <i class="fa-solid fa-cube"></i>
                            </div>
                            <span class="font-bold text-xl text-gray-800 tracking-tight group-hover:text-indigo-600 transition-colors">UAC Toolbox</span>
                        </a>
                        <span class="text-gray-400 mx-2">/</span>
                        <span class="font-semibold text-gray-600">Bib Fetch</span>
                    </div>
                    <div class="hidden md:flex space-x-8 text-sm font-medium text-gray-600">
                        <a href="/" class="nav-link hover:text-indigo-600 transition-colors">首页</a>
                        <a href="/md_to_word/" class="nav-link hover:text-indigo-600 transition-colors">Md转Word</a>
                        <a href="#" class="nav-link text-indigo-600 font-bold">Bib获取</a>
                    </div>
                </div>
            </div>
        </nav>

        <div class="flex-grow container mx-auto px-4 py-8 max-w-5xl">
            
            <div class="text-center mb-10">
                <h1 class="text-4xl font-extrabold text-gray-900 mb-2">
                    <i class="fa-solid fa-book-bookmark text-indigo-600 mr-3"></i>DBLP BibTeX 批量获取
                </h1>
                <p class="text-gray-500">基于 DBLP API 的智能文献引用生成工具</p>
            </div>
            
            <!-- 状态栏 -->
            <div id="apiStatus" class="mb-8 p-4 rounded-xl glass border-l-4 border-indigo-500 flex items-center gap-3 animate-pulse">
                <i class="fa-solid fa-circle-notch fa-spin text-indigo-600"></i>
                <span class="font-medium text-gray-700">正在检查 DBLP 连通性...</span>
            </div>
            
            <!-- 主要内容区：双栏布局 -->
            <div class="grid lg:grid-cols-3 gap-8">
                
                <!-- 左侧：输入控制区 -->
                <div class="lg:col-span-1 space-y-6">
                    <!-- 使用说明卡片 -->
                    <div class="glass rounded-2xl p-6">
                        <h3 class="font-bold text-gray-800 mb-4 flex items-center gap-2">
                            <i class="fa-regular fa-lightbulb text-yellow-500"></i> 使用说明
                        </h3>
                        <ol class="text-sm text-gray-600 space-y-2 list-decimal list-inside">
                            <li>输入论文标题或关键词</li>
                            <li>点击"开始搜索"按钮</li>
                            <li>系统自动匹配并生成 BibTeX</li>
                            <li>支持批量下载结果</li>
                        </ol>
                        <div id="sourceTip" class="mt-4 text-xs text-gray-400 bg-gray-50 p-2 rounded border border-gray-100">
                            无需 API Key，直接可用
                        </div>
                    </div>

                    <!-- 控制表单 -->
                    <div class="glass rounded-2xl p-6">
                        <!-- Source Selector -->
                        <div class="mb-4">
                            <label class="block text-sm font-semibold text-gray-700 mb-2">数据来源</label>
                            <div class="flex gap-4">
                                <label class="flex items-center gap-2 cursor-pointer">
                                    <input type="radio" name="source" value="dblp" checked onchange="toggleSource()" class="w-4 h-4 text-indigo-600 focus:ring-indigo-500">
                                    <span class="text-sm text-gray-700">DBLP</span>
                                </label>
                                <label class="flex items-center gap-2 cursor-pointer">
                                    <input type="radio" name="source" value="google_scholar" onchange="toggleSource()" class="w-4 h-4 text-indigo-600 focus:ring-indigo-500">
                                    <span class="text-sm text-gray-700">Google Scholar</span>
                                </label>
                            </div>
                        </div>

                        <!-- API Key Input (Hidden by default) -->
                        <div id="apiKeyField" class="mb-4 hidden">
                            <label for="apiKey" class="block text-sm font-semibold text-gray-700 mb-2">
                                SerpApi Key <span class="text-red-500">*</span>
                            </label>
                            <input type="password" id="apiKey" placeholder="输入 SerpApi Key" onchange="updateSerpApiUsage()"
                                class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all bg-white/50">
                            <p class="text-xs text-gray-400 mt-1">Google Scholar 搜索必需</p>
                            <div id="usageInfo" class="mt-2 text-xs p-2 rounded hidden bg-blue-50 text-blue-700 border border-blue-100 flex items-center gap-2">
                                <i class="fa-solid fa-chart-pie"></i>
                                <span id="usageText">正在获取用量信息...</span>
                            </div>
                        </div>

                        <div class="mb-4" id="maxResultsField">
                            <label for="maxResults" class="block text-sm font-semibold text-gray-700 mb-2">
                                每项最大结果数
                            </label>
                            <div class="flex items-center gap-2">
                                <input type="number" id="maxResults" value="5" min="1" max="10" 
                                    class="w-full px-4 py-2 rounded-lg border border-gray-200 focus:ring-2 focus:ring-indigo-500 focus:border-indigo-500 outline-none transition-all bg-white/50">
                            </div>
                            <p class="text-xs text-gray-400 mt-1">建议 1-5 之间以加快速度</p>
                        </div>
                        
                        <div class="flex flex-col gap-3">
                            <button onclick="searchPapers()" id="searchBtn" 
                                class="w-full py-3 px-4 bg-indigo-600 hover:bg-indigo-700 text-white font-semibold rounded-xl shadow-lg shadow-indigo-200 transition-all transform hover:-translate-y-1 flex items-center justify-center gap-2">
                                <i class="fa-solid fa-magnifying-glass"></i> 开始搜索
                            </button>
                            <button onclick="downloadAll()" id="downloadBtn" disabled
                                class="w-full py-3 px-4 bg-white border border-gray-200 text-gray-400 font-semibold rounded-xl transition-all cursor-not-allowed flex items-center justify-center gap-2 group">
                                <i class="fa-solid fa-download"></i> 下载 BibTeX
                            </button>
                        </div>
                    </div>
                </div>

                <!-- 右侧：输入与结果区 -->
                <div class="lg:col-span-2 space-y-6">
                    <!-- 输入框 -->
                    <div class="glass rounded-2xl p-1">
                        <textarea id="keywords" rows="6" 
                            class="w-full p-4 rounded-xl bg-white/50 border-none focus:ring-0 resize-y placeholder-gray-400 text-gray-700"
                            placeholder="在此输入论文标题，每行一个...&#10;&#10;例如：&#10;Attention is all you need&#10;BERT: Pre-training of Deep Bidirectional Transformers"></textarea>
                    </div>

                    <!-- 结果展示区 -->
                    <div id="results" class="space-y-4">
                        <!-- 初始空状态 -->
                        <div class="text-center py-12 text-gray-400">
                            <i class="fa-solid fa-paper-plane text-4xl mb-4 opacity-30"></i>
                            <p>准备就绪，等待输入...</p>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        
        <script>
            let currentResults = [];
            
            window.addEventListener('DOMContentLoaded', () => checkAPIStatus('dblp'));
            
            async function checkAPIStatus(source) {
                const statusDiv = document.getElementById('apiStatus');
                const name = source === 'google_scholar' ? 'Google Scholar (SerpApi)' : 'DBLP';
                const endpoint = source === 'google_scholar' ? 'api/check-serpapi' : 'api/check-dblp';
                
                statusDiv.className = 'mb-8 p-4 rounded-xl glass border-l-4 border-indigo-500 flex items-center gap-3 animate-pulse';
                statusDiv.innerHTML = `
                    <i class="fa-solid fa-circle-notch fa-spin text-indigo-600"></i>
                    <span class="font-medium text-gray-700">正在检查 ${name} 连通性...</span>
                `;

                try {
                    const response = await fetch(endpoint);
                    const data = await response.json();
                    
                    statusDiv.classList.remove('animate-pulse');
                    if (data.reachable) {
                        statusDiv.className = 'mb-8 p-4 rounded-xl glass border-l-4 border-green-500 flex items-center gap-3 bg-green-50/50';
                        statusDiv.innerHTML = `
                            <div class="w-8 h-8 rounded-full bg-green-100 flex items-center justify-center text-green-600">
                                <i class="fa-solid fa-check"></i>
                            </div>
                            <div>
                                <h4 class="font-bold text-green-800">服务正常</h4>
                                <p class="text-sm text-green-600">已成功连接至 ${name}</p>
                            </div>
                        `;
                    } else {
                        throw new Error('Unreachable');
                    }
                } catch (error) {
                    statusDiv.className = 'mb-8 p-4 rounded-xl glass border-l-4 border-yellow-500 flex items-center gap-3 bg-yellow-50/50';
                    statusDiv.innerHTML = `
                        <div class="w-8 h-8 rounded-full bg-yellow-100 flex items-center justify-center text-yellow-600">
                            <i class="fa-solid fa-triangle-exclamation"></i>
                        </div>
                        <div>
                            <h4 class="font-bold text-yellow-800">连接受限</h4>
                            <p class="text-sm text-yellow-600">无法直接访问 ${name}，请检查网络连接</p>
                        </div>
                    `;
                    console.error('Failed to check API status:', error);
                }
            }
            
            function toggleSource() {
                const source = document.querySelector('input[name="source"]:checked').value;
                const apiKeyField = document.getElementById('apiKeyField');
                const maxResultsField = document.getElementById('maxResultsField');
                const sourceTip = document.getElementById('sourceTip');
                
                checkAPIStatus(source);

                if (source === 'google_scholar') {
                    apiKeyField.classList.remove('hidden');
                    maxResultsField.classList.add('hidden');
                    sourceTip.textContent = '使用 SerpAPI';
                    updateSerpApiUsage();
                } else {
                    apiKeyField.classList.add('hidden');
                    maxResultsField.classList.remove('hidden');
                    sourceTip.textContent = '无需 API Key，直接可用';
                }
            }

            async function updateSerpApiUsage() {
                const apiKey = document.getElementById('apiKey').value;
                const usageInfo = document.getElementById('usageInfo');
                const usageText = document.getElementById('usageText');

                if (!apiKey) {
                    usageInfo.classList.add('hidden');
                    return;
                }

                usageInfo.classList.remove('hidden');
                usageText.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> 正在获取用量...';
                
                try {
                    const response = await fetch(`api/check-serpapi-usage?api_key=${encodeURIComponent(apiKey)}`);
                    const data = await response.json();

                    if (data.error) {
                        usageText.innerHTML = `<span class="text-red-600">${data.error}</span>`;
                    } else {
                        // Display usage based on plan type
                        const searchesLeft = data.total_searches_left || 0;
                        const planName = data.plan_name || 'Free';
                        const monthUsage = data.this_month_usage || 0;
                        const monthLimit = data.searches_per_month || 0;
                        
                        usageText.innerHTML = `
                            <div class="flex flex-col gap-1">
                                <span class="font-bold">${planName}</span>
                                <span>剩余搜索次数: <strong>${searchesLeft}</strong> / ${monthLimit}</span>
                                <span class="text-gray-500">本月已用: ${monthUsage}</span>
                            </div>
                        `;
                    }
                } catch (error) {
                    usageText.innerHTML = '<span class="text-red-600">无法连接至服务器</span>';
                }
            }

            async function searchPapers() {
                const keywordsText = document.getElementById('keywords').value;
                const maxResults = parseInt(document.getElementById('maxResults').value);
                const source = document.querySelector('input[name="source"]:checked').value;
                const apiKey = document.getElementById('apiKey').value;

                const keywords = keywordsText.split('\\n').map(k => k.trim()).filter(k => k.length > 0);
                
                if (keywords.length === 0) {
                    alert('请输入至少一个关键词或论文标题！');
                    return;
                }

                if (source === 'google_scholar' && !apiKey) {
                    alert('请填写 SerpApi Key！');
                    return;
                }
                
                const resultsDiv = document.getElementById('results');
                const searchBtn = document.getElementById('searchBtn');
                
                searchBtn.disabled = true;
                searchBtn.innerHTML = '<i class="fa-solid fa-circle-notch fa-spin"></i> 搜索中...';
                searchBtn.classList.add('opacity-75');
                
                resultsDiv.innerHTML = `
                    <div class="glass rounded-2xl p-12 text-center">
                        <div class="inline-block p-4 rounded-full bg-indigo-50 mb-4">
                            <i class="fa-solid fa-satellite-dish text-3xl text-indigo-600 fa-beat"></i>
                        </div>
                        <h3 class="text-xl font-bold text-gray-800">正在检索文献...</h3>
                        <p class="text-gray-500 mt-2">正在处理 ${keywords.length} 个关键词，请稍候</p>
                    </div>
                `;
                
                try {
                    const response = await fetch('api/search', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify({ 
                            keywords: keywords, 
                            max_results: maxResults,
                            source: source,
                            api_key: apiKey
                        })
                    });
                    
                    if (!response.ok) throw new Error('Search failed');
                    
                    const data = await response.json();
                    currentResults = data.results;
                    
                    if (source === 'google_scholar') {
                        updateSerpApiUsage();
                    }

                    if (data.total === 0) {
                        resultsDiv.innerHTML = `
                            <div class="glass rounded-2xl p-8 text-center border border-red-200 bg-red-50/30">
                                <i class="fa-regular fa-face-frown text-4xl text-red-400 mb-4"></i>
                                <h3 class="text-lg font-bold text-gray-800">未找到相关结果</h3>
                                <p class="text-gray-500">请尝试更换关键词或检查拼写</p>
                            </div>
                        `;
                    } else {
                        displayResults(data);
                        const dlBtn = document.getElementById('downloadBtn');
                        dlBtn.disabled = false;
                        dlBtn.classList.remove('bg-white', 'text-gray-400', 'cursor-not-allowed', 'border-gray-200');
                        dlBtn.classList.add('bg-purple-600', 'hover:bg-purple-700', 'text-white', 'shadow-lg', 'shadow-purple-200', 'border-transparent', 'transform', 'hover:-translate-y-1');
                    }
                } catch (error) {
                    resultsDiv.innerHTML = `
                        <div class="glass rounded-2xl p-6 border border-red-200 bg-red-50/50 flex items-start gap-4">
                            <i class="fa-solid fa-circle-xmark text-red-500 text-xl mt-1"></i>
                            <div>
                                <h3 class="font-bold text-gray-800">搜索发生错误</h3>
                                <p class="text-red-600 text-sm mt-1">${error.message}</p>
                            </div>
                        </div>
                    `;
                } finally {
                    searchBtn.disabled = false;
                    searchBtn.innerHTML = '<i class="fa-solid fa-magnifying-glass"></i> 开始搜索';
                    searchBtn.classList.remove('opacity-75');
                }
            }
            
            function displayResults(data) {
                const resultsDiv = document.getElementById('results');
                
                let html = `
                    <div class="flex items-center justify-between mb-4 px-2">
                        <div class="text-sm font-bold text-gray-500 uppercase tracking-wider">搜索结果</div>
                        <span class="bg-indigo-100 text-indigo-700 px-3 py-1 rounded-full text-xs font-bold">
                            共找到 ${data.total} 篇
                        </span>
                    </div>
                `;
                
                data.results.forEach((result, index) => {
                    html += `
                        <div class="glass rounded-xl p-6 transition-all hover:shadow-lg hover:bg-white/80 group border border-transparent hover:border-indigo-100">
                            <div class="flex gap-4">
                                <div class="hidden sm:flex flex-col items-center justify-center w-12 h-12 rounded-lg bg-gray-100 text-gray-500 font-bold text-lg group-hover:bg-indigo-600 group-hover:text-white transition-colors shrink-0">
                                    ${index + 1}
                                </div>
                                <div class="flex-grow min-w-0">
                                    <h3 class="text-lg font-bold text-gray-800 mb-2 leading-snug group-hover:text-indigo-700 transition-colors">
                                        ${escapeHtml(result.title)}
                                    </h3>
                                    <div class="flex flex-wrap gap-y-2 gap-x-4 text-sm text-gray-500 mb-4">
                                        <span class="flex items-center gap-1">
                                            <i class="fa-regular fa-user text-indigo-400"></i> ${escapeHtml(result.authors)}
                                        </span>
                                        <span class="flex items-center gap-1">
                                            <i class="fa-regular fa-calendar text-indigo-400"></i> ${result.year}
                                        </span>
                                    </div>
                                    <div class="relative">
                                        <pre class="bibtex-code bg-gray-900 text-gray-300 p-4 rounded-lg text-xs overflow-x-auto border border-gray-700 custom-scrollbar shadow-inner">${escapeHtml(result.bibtex)}</pre>
                                        <button onclick="copyToClipboard(this)" class="absolute top-2 right-2 p-2 rounded bg-gray-700 hover:bg-gray-600 text-white text-xs transition-colors" title="复制 BibTeX">
                                            <i class="fa-regular fa-copy"></i>
                                        </button>
                                    </div>
                                </div>
                            </div>
                        </div>
                    `;
                });
                
                resultsDiv.innerHTML = html;
            }
            
            async function downloadAll() {
                if (currentResults.length === 0) return;
                
                const btn = document.getElementById('downloadBtn');
                const originalText = btn.innerHTML;
                btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> 处理中...';
                
                try {
                    const response = await fetch('api/download', {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify(currentResults)
                    });
                    
                    if (!response.ok) throw new Error('Download failed');
                    
                    const blob = await response.blob();
                    const url = window.URL.createObjectURL(blob);
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = 'references.bib';
                    document.body.appendChild(a);
                    a.click();
                    window.URL.revokeObjectURL(url);
                    document.body.removeChild(a);
                    
                } catch (error) {
                    alert('下载失败: ' + error.message);
                } finally {
                    btn.innerHTML = originalText;
                }
            }
            
            function escapeHtml(text) {
                const div = document.createElement('div');
                div.textContent = text;
                return div.innerHTML;
            }

            function copyToClipboard(btn) {
                const pre = btn.previousElementSibling;
                navigator.clipboard.writeText(pre.textContent).then(() => {
                    const icon = btn.querySelector('i');
                    icon.className = 'fa-solid fa-check text-green-400';
                    setTimeout(() => {
                        icon.className = 'fa-regular fa-copy';
                    }, 2000);
                });
            }
        </script>
    </body>
    </html>
    """
    return HTMLResponse(content=html_content)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
