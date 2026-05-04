import sys
import zipfile
import xml.etree.ElementTree as ET


def extract_text_from_docx(path: str) -> str:
    with zipfile.ZipFile(path) as z:
        xml = z.read('word/document.xml')
    ns = {'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    root = ET.fromstring(xml)
    paragraphs = []
    for para in root.findall('.//w:p', ns):
        texts = [t.text for t in para.findall('.//w:t', ns) if t.text]
        if texts:
            paragraphs.append(''.join(texts))
    return '\n'.join(paragraphs)


if __name__ == '__main__':
    path = sys.argv[1] if len(sys.argv) > 1 else 'docs/SAD_Function_Reference.docx'
    try:
        text = extract_text_from_docx(path)
        print(text)
    except Exception as e:
        print('ERROR:', e)
        sys.exit(2)
