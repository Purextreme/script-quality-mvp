from typing import Literal

from pydantic import BaseModel, Field


class UserInput(BaseModel):
    product_name: str = ""
    product_info: str = ""
    selling_points: list[str] = Field(default_factory=list)
    target_audience: str = ""
    platform: str = ""
    video_duration: str = ""
    style: str = ""
    constraints: list[str] = Field(default_factory=list)
    shot_count: int = 10


class ScriptShot(BaseModel):
    index: int
    visual: str = ""
    camera: str = ""
    voiceover: str = ""
    subtitle: str = ""
    product_selling_point: str = ""
    production_note: str = ""
    risk_note: str = ""


class ScriptOutput(BaseModel):
    title: str = ""
    concept: str = ""
    shots: list[ScriptShot] = Field(default_factory=list)


class ReviewIssue(BaseModel):
    severity: Literal["low", "medium", "high"] | str = "high"
    shot_index: int | None = None
    problem: str = ""
    reason: str = ""
    suggestion: str = ""


class ShotReview(BaseModel):
    index: int
    score: int = 0
    hard_fail: bool = False
    comment: str = ""


class ReviewOutput(BaseModel):
    overall_score: int = 0
    hard_fail: bool = False
    summary: str = ""
    issues: list[ReviewIssue] = Field(default_factory=list)
    shot_reviews: list[ShotReview] = Field(default_factory=list)


class JudgeScores(BaseModel):
    selling_point_coverage: int = 0
    relevance: int = 0
    logic: int = 0
    accuracy: int = 0
    creativity: int = 0
    production_feasibility: int = 0
    rhythm: int = 0
    brand_safety: int = 0


class JudgeScoreOutput(BaseModel):
    candidate_id: str = "A"
    total_score: int = 0
    scores: JudgeScores = Field(default_factory=JudgeScores)
    hard_fail: bool = False
    strengths: list[str] = Field(default_factory=list)
    weaknesses: list[str] = Field(default_factory=list)
    final_comment: str = ""


SCRIPT_SCHEMA_EXAMPLE = {
    "title": "",
    "concept": "",
    "shots": [
        {
            "index": 1,
            "visual": "",
            "camera": "",
            "voiceover": "",
            "subtitle": "",
            "product_selling_point": "",
            "production_note": "",
            "risk_note": "",
        }
    ],
}

REVIEW_SCHEMA_EXAMPLE = {
    "overall_score": 0,
    "hard_fail": False,
    "summary": "",
    "issues": [
        {
            "severity": "high",
            "shot_index": 1,
            "problem": "",
            "reason": "",
            "suggestion": "",
        }
    ],
    "shot_reviews": [
        {
            "index": 1,
            "score": 0,
            "hard_fail": False,
            "comment": "",
        }
    ],
}

JUDGE_SCHEMA_EXAMPLE = {
    "candidate_id": "A",
    "total_score": 0,
    "scores": {
        "selling_point_coverage": 0,
        "relevance": 0,
        "logic": 0,
        "accuracy": 0,
        "creativity": 0,
        "production_feasibility": 0,
        "rhythm": 0,
        "brand_safety": 0,
    },
    "hard_fail": False,
    "strengths": [],
    "weaknesses": [],
    "final_comment": "",
}
