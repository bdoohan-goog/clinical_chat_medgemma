import datetime
import requests
from bs4 import BeautifulSoup
from flask import Flask, render_template, request

app = Flask(__name__)

# --- CONFIGURATION ---
# User-Agent ensures PubMed doesn't block us for being a script
HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

def get_wikimedia_images(query):
    """
    Fetches images from Wikimedia Commons API.
    Returns: List of dicts with 'url', 'title', 'license'.
    """
    endpoint = "https://commons.wikimedia.org/w/api.php"
    # Specific query for medical imagery
    search_query = f"{query} scan OR {query} medical x-ray"
    
    params = {
        "action": "query",
        "format": "json",
        "generator": "search",
        "gsrnamespace": 6,       # Namespace 6 = Files
        "gsrsearch": search_query,
        "gsrlimit": 4,           # Fetch 4 images
        "prop": "imageinfo",
        "iiprop": "url|extmetadata"
    }
    
    try:
        response = requests.get(endpoint, params=params, headers=HEADERS, timeout=5)
        data = response.json()
        
        images = []
        pages = data.get("query", {}).get("pages", {})
        
        for page_id, page_data in pages.items():
            if "imageinfo" in page_data:
                info = page_data["imageinfo"][0]
                metadata = info.get("extmetadata", {})
                
                # Title cleanup: remove 'File:' and extension
                title_raw = page_data.get("title", "").replace("File:", "")
                title_clean = title_raw.rsplit('.', 1)[0].replace('_', ' ')
                
                images.append({
                    "url": info.get("url"),
                    "title": title_clean,
                    "license": metadata.get("LicenseShortName", {}).get("value", "Public Domain")
                })
        return images
    except Exception as e:
        print(f"Error fetching images: {e}")
        return []

def get_pubmed_results(query):
    """
    Scrapes PubMed search results for Clinical Trials from the last 1 year.
    Returns: List of dicts with 'title', 'url', 'snippet', 'citation'.
    """
    base_url = "https://pubmed.ncbi.nlm.nih.gov/"
    params = {
        "term": query,
        "filter": ["datesearch.y_1", "pubt.clinicaltrial"], # Last 1 year, Clinical Trials
        "sort": "date"
    }

    try:
        response = requests.get(base_url, params=params, headers=HEADERS, timeout=10)
        soup = BeautifulSoup(response.text, 'html.parser')
        
        articles = []
        # 'full-docsum' is the container for search results on PubMed
        results = soup.find_all('article', class_='full-docsum')[:5]

        for result in results:
            # Extract Title
            title_tag = result.find('a', class_='docsum-title')
            title = title_tag.text.strip() if title_tag else "No Title Available"
            
            # Extract URL
            href = title_tag['href'] if title_tag else ""
            link = f"https://pubmed.ncbi.nlm.nih.gov{href}" if href else "#"
            
            # Extract Snippet
            snippet_tag = result.find('div', class_='full-view-snippet')
            snippet = snippet_tag.text.strip() if snippet_tag else "No abstract preview available."
            
            # Extract Citation/Authors
            citation_tag = result.find('span', class_='docsum-authors')
            citation = citation_tag.text.strip() if citation_tag else "Unknown Authors"

            articles.append({
                "title": title,
                "url": link,
                "snippet": snippet,
                "citation": citation
            })
            
        return articles

    except Exception as e:
        print(f"Error fetching PubMed data: {e}")
        return []

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        query = request.form.get('query')
        
        # 1. Fetch Images from Wikimedia
        images = get_wikimedia_images(query)
        
        # 2. Fetch Text Results from PubMed
        articles = get_pubmed_results(query)
        
        findings = {
            "query": query,
            "date": datetime.date.today().strftime("%B %d, %Y"),
        }
        
        return render_template(
            'report.html', 
            findings=findings, 
            images=images, 
            articles=articles
        )
    
    return render_template('base.html')

if __name__ == '__main__':
    # Runs the app on localhost:8080
    app.run(debug=True, port=8080)