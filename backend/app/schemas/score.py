"""Request and response schemas for applicant scoring."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

MAX_BATCH_SIZE = 100
ScoreVariant = Literal["standard", "thin_file"]


class ScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant: ScoreVariant = "standard"
    applicant: dict[str, Any]


EducationType = Literal[
    "Academic degree",
    "Higher education",
    "Incomplete higher",
    "Lower secondary",
    "Secondary / secondary special",
]
OccupationType = Literal[
    "Accountants",
    "Cleaning staff",
    "Cooking staff",
    "Core staff",
    "Drivers",
    "HR staff",
    "High skill tech staff",
    "IT staff",
    "Laborers",
    "Low-skill Laborers",
    "Managers",
    "Medicine staff",
    "Private service staff",
    "Realty agents",
    "Sales staff",
    "Secretaries",
    "Security staff",
    "Waiters/barmen staff",
]
OrganizationType = Literal[
    "Advertising",
    "Agriculture",
    "Bank",
    "Business Entity Type 1",
    "Business Entity Type 2",
    "Business Entity Type 3",
    "Cleaning",
    "Construction",
    "Culture",
    "Electricity",
    "Emergency",
    "Government",
    "Hotel",
    "Housing",
    "Industry: type 1",
    "Industry: type 10",
    "Industry: type 11",
    "Industry: type 12",
    "Industry: type 13",
    "Industry: type 2",
    "Industry: type 3",
    "Industry: type 4",
    "Industry: type 5",
    "Industry: type 6",
    "Industry: type 7",
    "Industry: type 8",
    "Industry: type 9",
    "Insurance",
    "Kindergarten",
    "Legal Services",
    "Medicine",
    "Military",
    "Mobile",
    "Other",
    "Police",
    "Postal",
    "Realtor",
    "Religion",
    "Restaurant",
    "School",
    "Security",
    "Security Ministries",
    "Self-employed",
    "Services",
    "Telecom",
    "Trade: type 1",
    "Trade: type 2",
    "Trade: type 3",
    "Trade: type 4",
    "Trade: type 5",
    "Transport: type 1",
    "Transport: type 2",
    "Transport: type 3",
    "Transport: type 4",
    "University",
    "XNA",
]
HousingType = Literal[
    "Co-op apartment",
    "House / apartment",
    "Municipal apartment",
    "Office apartment",
    "Rented apartment",
    "With parents",
]
FamilyStatus = Literal[
    "Civil marriage",
    "Married",
    "Separated",
    "Single / not married",
    "Unknown",
    "Widow",
]


class FormApplicant(BaseModel):
    model_config = ConfigDict(extra="forbid")

    AMT_CREDIT: float = Field(gt=0, le=4_050_000)
    AMT_GOODS_PRICE: float = Field(gt=0)
    AMT_INCOME_TOTAL: float = Field(gt=0)
    DAYS_EMPLOYED: float | None = Field(default=None, ge=-21_915, le=0)
    NAME_EDUCATION_TYPE: EducationType
    OCCUPATION_TYPE: OccupationType | None = None
    ORGANIZATION_TYPE: OrganizationType | None = None
    NAME_HOUSING_TYPE: HousingType | None = None
    EXT_SOURCE_1: float | None = Field(default=None, ge=0, le=1)
    DAYS_BIRTH: float | None = Field(default=None, ge=-36_525, le=-6_574)
    CODE_GENDER: Literal["F", "M", "XNA"] | None = None
    FLAG_OWN_CAR: Literal["Y", "N"]
    NAME_FAMILY_STATUS: FamilyStatus | None = None
    DAYS_ID_PUBLISH: float | None = Field(default=None, ge=-7_305, le=0)


class FormScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant: ScoreVariant = "standard"
    applicant: FormApplicant


class FormCompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    applicant: FormApplicant


class ScoreInputSchemaResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant: ScoreVariant
    features: list[str] = Field(min_length=1)
    numeric_features: list[str] = Field(min_length=1)
    categorical_features: list[str] = Field(min_length=1)
    max_batch_size: int = Field(gt=0, le=MAX_BATCH_SIZE)


class ReasonCode(BaseModel):
    model_config = ConfigDict(extra="forbid")

    feature: str = Field(min_length=1)
    shap_value: float
    effect: Literal["increases_risk", "decreases_risk"]


class ScoreResponse(BaseModel):
    model_config = ConfigDict(extra="forbid", protected_namespaces=())

    variant: Literal["standard", "thin_file"]
    model_version: str = Field(min_length=1)
    default_probability: float = Field(ge=0, le=1)
    decision_threshold: float = Field(default=0.5, ge=0, le=1)
    prediction: Literal[0, 1]
    reasons: list[ReasonCode] = Field(min_length=1, max_length=5)


class ScoreCompareRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    applicant: dict[str, Any]


class ScoreCompareResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    standard: ScoreResponse
    thin_file: ScoreResponse


class BatchScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    variant: Literal["standard", "thin_file"] = "standard"
    applicants: list[dict[str, Any]] = Field(
        min_length=1,
        max_length=MAX_BATCH_SIZE,
    )


class BatchScoreResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    results: list[ScoreResponse] = Field(
        min_length=1,
        max_length=MAX_BATCH_SIZE,
    )
