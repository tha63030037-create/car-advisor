# -*- coding: utf-8 -*-
from typing import Union, List, Optional, Dict, Any
from typing_extensions import Annotated, Literal
from pydantic import BaseModel, Field, field_validator


class BaseFeedbackPayload(BaseModel):
    session_id: str = Field(..., description="Anonymous UUID stored in localStorage")
    recommended_car_id: Optional[int] = None
    top3: Optional[List[Any]] = None
    match_score: Optional[float] = None
    quiz_answers: Optional[Dict[str, Any]] = None
    source: Optional[str] = None
    app_version: Optional[str] = "1.0.0"


class RatingFeedbackPayload(BaseFeedbackPayload):
    kind: Literal["rating"] = "rating"
    rating: int = Field(..., ge=0, le=1, description="1 for thumbs up, 0 for thumbs down")
    reasons: Optional[List[str]] = Field(default_factory=list)
    message: Optional[str] = Field(None, max_length=300)


class UnclearQuestionPayload(BaseFeedbackPayload):
    kind: Literal["unclear_question"] = "unclear_question"
    question_id: str = Field(..., min_length=1)
    stage: int = Field(..., ge=1)


class FullFormFeedbackPayload(BaseFeedbackPayload):
    kind: Literal["full_form"] = "full_form"
    feedback_type: str = Field(..., min_length=1)
    rating: Optional[int] = Field(None, ge=1, le=5)
    message: str = Field(..., min_length=10, max_length=1000)
    purchased_car: Optional[str] = Field(None, max_length=255)
    email: Optional[str] = Field(None, max_length=255)
    category_ratings: Optional[Dict[str, int]] = Field(None, description="Scores 1-5 for accuracy, tco, quiz, checklist, overall")
    consent: bool = Field(..., description="PDPA consent is required")

    @field_validator("consent")
    @classmethod
    def validate_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("PDPA consent is required to submit feedback.")
        return v


class FlowPrefPayload(BaseFeedbackPayload):
    """One tap in the chat after the first matches (advisor feedback 11 Dec 2026): does the user like
    answering one question at a time, or only the 3 main dimensions (budget, use/powertrain, brand)
    and then talking in the chat?"""
    kind: Literal["flow_pref"] = "flow_pref"
    choice: Literal["one_by_one", "three_main", "chat_only"]
    flow_used: Literal["quick", "steps", "chat"]
    answered: int = Field(0, ge=0, le=20)
    skipped: int = Field(0, ge=0, le=20)


class SusFeedbackPayload(BaseFeedbackPayload):
    """
    In-app SUS questionnaire (System Usability Scale, Brooke 1996): 10 items on a 1-5 scale,
    plus 2 KUI CAR questions (trust in the results, understanding of the scores, 1-5) and an optional comment.
    """
    kind: Literal["sus"] = "sus"
    sus: List[int] = Field(..., min_length=10, max_length=10, description="Answers to SUS items 1-10, each 1-5")
    trust: int = Field(..., ge=1, le=5, description="Q11: the recommended cars fit my budget and use")
    understand: int = Field(..., ge=1, le=5, description="Q12: I understand why each car got its score")
    message: Optional[str] = Field(None, max_length=1000)
    flow_used: Optional[Literal["chat", "manual", "both"]] = None
    consent: bool = Field(..., description="Consent to use the answers for the study")

    @field_validator("sus")
    @classmethod
    def validate_sus(cls, v: List[int]) -> List[int]:
        if any((not isinstance(x, int)) or x < 1 or x > 5 for x in v):
            raise ValueError("Each SUS answer must be 1-5.")
        return v

    @field_validator("consent")
    @classmethod
    def validate_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Consent is required to submit the questionnaire.")
        return v


FeedbackPayload = Union[
    RatingFeedbackPayload,
    UnclearQuestionPayload,
    FullFormFeedbackPayload,
    FlowPrefPayload,
    SusFeedbackPayload,
]



class FeedbackResponse(BaseModel):
    status: str
    id: int
    message: str


class ReasonCount(BaseModel):
    reason: str
    count: int


class UnclearQuestionCount(BaseModel):
    question_id: str
    stage: int
    count: int


class FeedbackSummaryResponse(BaseModel):
    total_submissions: int
    thumbs_up_count: int
    thumbs_down_count: int
    top_down_reasons: List[ReasonCount]
    most_flagged_unclear_questions: List[UnclearQuestionCount]
    purchased_in_top3_percentage: float
    full_form_count: int
    unclear_question_count: int
    category_averages: Optional[Dict[str, float]] = None
    category_counts: Optional[Dict[str, int]] = None
