def calculate_score(candidate_skills,job_skills):

    match=0

    for skill in job_skills:
        if skill in candidate_skills:
            match+=1

    score=(match/len(job_skills))*10

    return round(score,2)