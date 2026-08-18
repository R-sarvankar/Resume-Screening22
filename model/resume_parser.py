import spacy
from pdfminer.high_level import extract_text

nlp = spacy.load("en_core_web_sm")

skills_db = [
"python","java","sql","machine learning","data science",
"flask","django","html","css","javascript"
]

def parse_resume(file_path):

    text = extract_text(file_path)

    found_skills=[]

    for skill in skills_db:
        if skill in text.lower():
            found_skills.append(skill)

    return {
        "skills":list(set(found_skills))
    }