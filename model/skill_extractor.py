skills_list = [
"python","java","machine learning","sql",
"data analysis","flask","deep learning",
"html","css","javascript"
]

def extract_skills(text):

    found = []

    for skill in skills_list:
        if skill in text.lower():
            found.append(skill)

    return found
