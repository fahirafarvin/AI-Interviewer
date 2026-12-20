from app.schemas.interview_schema import InterviewCreate


def test_candidate_fields_are_trimmed():
    payload = InterviewCreate(candidate_name="  Alex  ", target_role=" Python Developer ")
    assert payload.candidate_name == "Alex"
    assert payload.target_role == "Python Developer"
