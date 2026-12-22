from enum import StrEnum
from pydantic import BaseModel, constr, Field, ConfigDict, field_validator
from typing_extensions import List, TypedDict
from typing import Literal, Optional, Dict
from langchain_core.documents import Document

from utils.dataset_links import check_dataset_link


class Role(StrEnum):
    SYSTEM = "system"
    ASSISTANT = "assistant"
    USER = "user"


class ChainType(StrEnum):
    DOCS = "docs"
    MAIN = "main"


class Message(BaseModel):
    role: constr(
        pattern=f"^({Role.ASSISTANT}|{Role.USER}|{Role.SYSTEM})$"
    )  # noqa: E501
    content: str


class ChatRequest(BaseModel):
    chain_type: ChainType = ChainType.DOCS
    messages: list[Message]


class Intent(StrEnum):
    DOCS = "docs"
    SMALLTALK = "smalltalk"
    UNCLEAR = "unclear"
    OFF_TOPIC = "off_topic"
    BLOCKED = "blocked"


class DeclineReason(StrEnum):
    UNRELATED_TOPIC = "unrelated_topic"
    UNRELATED_CODE = "unrelated_code"
    INSTRUCTION_OVERRIDE = "instruction_override"
    IMPERSONATION = "impersonation"
    POLITICAL_OR_PERSONAL = "political_or_personal"
    HARMFUL = "harmful"


class QueryAnalysis(BaseModel):
    """Structured output of the query analysis step in the docs RAG graph"""

    intent: Intent = Field(description="Category of the latest user message")
    language: Literal["en", "ms"] = Field(
        description="Language of the latest user message"
    )
    standalone_question: str = Field(
        description="Sanitised, self-contained rewrite of the latest user message"
    )
    search_queries: List[str] = Field(
        default_factory=list,
        description="Search queries in English for the documentation vectorstore",
    )
    decline_reason: Optional[DeclineReason] = Field(
        default=None, description="For off_topic and blocked: why it is declined"
    )
    topic: str = Field(
        default="",
        description="For off_topic only: neutral label of what was asked, at most 6 words",
    )


class HealthCheck(BaseModel):
    status: str = "OK"


class TokenUpdate(BaseModel):
    ROLLING_TOKEN: str


class TokenUpdateResponse(BaseModel):
    message: str


# Meta generator schema
class FieldMetadata(BaseModel):
    name: str = Field(description="The name of the field")
    title_en: str = Field(description="The title of the field in English")
    title_ms: str = Field(description="The title of the field in Malay")
    description_en: str = Field(description="The description of the field in English")
    description_ms: str = Field(description="The description of the field in Malay")


class DatasetMetadata(BaseModel):
    title_en: str = Field(description="The title of the dataset in English")
    title_ms: str = Field(description="The title of the dataset in Malay")
    description_en: str = Field(description="The description of the dataset in English")
    description_ms: str = Field(description="The description of the dataset in Malay")
    methodology_en: str = Field(description="The methodology of the dataset in English")
    methodology_ms: str = Field(description="The methodology of the dataset in Malay")
    caveat_en: str = Field(description="The caveats of the dataset in English")
    caveat_ms: str = Field(description="The caveats of the dataset in Malay")
    fields: list[FieldMetadata] = Field(description="The fields of the dataset")
    translations_en: Optional[Dict[str, str]] = Field(description="To be ignored")
    translations_ms: Optional[Dict[str, str]] = Field(description="To be ignored")


class State(TypedDict):
    input_data: dict
    similar_datasets: List[Document]


class OutputState(TypedDict):
    answer: DatasetMetadata


# Characters allowed in each field that goes into the prompt
MAX_FIELD_CHARS = {
    "title_en": 500,
    "description_en": 5000,
    "frequency": 500,
    "geography": 2000,
    "demography": 2000,
}


class GenerateMetaRequest(BaseModel):
    input_data: dict

    @field_validator("input_data")
    @classmethod
    def check_links(cls, value: dict) -> dict:
        for key in ("link_csv", "link_parquet"):
            if value.get(key):
                check_dataset_link(value[key])
        return value

    @field_validator("input_data")
    @classmethod
    def check_lengths(cls, value: dict) -> dict:
        for key, limit in MAX_FIELD_CHARS.items():
            if len(str(value.get(key, ""))) > limit:
                raise ValueError(f"{key} is over {limit} characters")
        return value


class GenerateMetaResponse(BaseModel):
    metadata: DatasetMetadata
