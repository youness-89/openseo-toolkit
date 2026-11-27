import argparse
import json
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
from html.parser import HTMLParser

class Audit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title=''; self.in_title=False; self.description=''; self.images=[]; self.links=[]; self.h1=0
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=='title': self.in_title=True
        if tag=='meta' and (a.get('name') or '').lower()=='description': self.description=a.get('content') or ''
        if tag=='img' and 'alt' not in a: self.images.append(a.get('src'))
        if tag=='a' and a.get('href'): self.links.append(a['href'])
        if tag=='h1': self.h1+=1
    def handle_endtag(self, tag):
        if tag=='title': self.in_title=False
    def handle_data(self, data):
        if self.in_title: self.title+=data

def audit(html, url):
    p=Audit(); p.feed(html); internal=set(); external=set()
    for href in p.links:
        target=urljoin(url,href); parts=urlsplit(target)
        if parts.scheme not in ('http','https'): continue
        (internal if parts.hostname==urlsplit(url).hostname else external).add(target.split('#')[0])
    return {'url':url,'title':p.title.strip(),'meta_description':p.description,'h1_count':p.h1,'images_missing_alt':p.images,'internal_links':sorted(internal),'external_links':sorted(external),'issues':[msg for condition,msg in [(not p.title.strip(),'Missing title'),(not p.description.strip(),'Missing meta description'),(p.h1==0,'Missing H1'),(bool(p.images),'Images missing alt attributes')] if condition]}

def main():
    parser=argparse.ArgumentParser(description='Single-page SEO audit'); parser.add_argument('url'); parser.add_argument('-o','--output'); args=parser.parse_args()
    if urlsplit(args.url).scheme not in ('http','https'): parser.error('Use an HTTP or HTTPS URL')
    with urlopen(Request(args.url,headers={'User-Agent':'OpenSEO-Toolkit/0.1'}),timeout=20) as response:
        data=response.read(2_000_001)
        if len(data)>2_000_000: parser.error('Page exceeds 2 MB limit')
        report=audit(data.decode(response.headers.get_content_charset() or 'utf-8',errors='replace'),response.geturl())
    result=json.dumps(report,indent=2,ensure_ascii=False)
    if args.output:
        with open(args.output,'w',encoding='utf-8') as f: f.write(result+'\n')
    else: print(result)
if __name__=='__main__': main()
