"""Download official WHO editions only. Leave unavailable editions out of the index."""
from pathlib import Path
import concurrent.futures
import urllib.request

root = Path(__file__).resolve().parents[1]/"data/knowledge/sources"
sources = {
    "chart":"10665/104772/9789241506823_Chartbook_eng.pdf",
    "exercise":"10665/104772/9789241506823_Module-3_eng.pdf",
    "pocket":"10665/81170/9789241548373_eng.pdf",
    "aware":"10665/365237/9789240062382-eng.pdf",
    "hearts":"10665/260421/WHO-NMH-NVI-18.2-eng.pdf",
    "diabetes":"10665/331710/WHO-UCN-NCD-20.1-eng.pdf",
}
def fetch(item):
    name, path = item
    try:
        url = ("https://cdn.who.int/media/docs/default-source/mca-documents/child/imci-integrated-management-of-childhood-illness/imci-in-service-training/imci-chart-booklet.pdf"
               if name == "chart" else "https://iris.who.int/bitstream/handle/"+path)
        data = urllib.request.urlopen(url,timeout=25).read()
        if data.startswith(b"%PDF"):
            (root/(name+".pdf")).write_bytes(data)
        print(name,len(data),data[:5])
    except OSError as e:
        print(name,str(e))

if __name__ == "__main__":
    root.mkdir(parents=True,exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        list(pool.map(fetch,sources.items()))
