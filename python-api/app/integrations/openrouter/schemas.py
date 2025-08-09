from enum import Enum
from typing import List, Literal, Optional, Dict, Any, Union
from pydantic import BaseModel, Field


class Role(str, Enum):
    SYSTEM = "system"
    USER = "user"
    ASSISTANT = "assistant"
    DEVELOPER = "developer"
    TOOL = "tool"


class Message(BaseModel):
    """
    Represents a single message in the conversation for chat completion.
    """

    role: Role = Field(
        ...,
        description="The role of the message author. One of 'system', 'user', 'assistant', 'developer', or 'tool'.",
    )
    content: str = Field(..., description="The contents of the message.")


class JsonSchemaDefinition(BaseModel):
    """
    Defines the structure of a strict JSON schema for structured responses.
    """

    name: str = Field(..., description="The name of the JSON schema.")
    strict: bool = Field(
        default=True, description="Whether to enforce strict JSON schema validation."
    )
    json_schema: Dict[str, Any] = Field(
        ..., alias="schema", description="The JSON schema definition."
    )


class ResponseFormat(BaseModel):
    """
    Used to enforce structured responses from compatible models.
    """

    type: Literal["json_schema"] = Field(
        ...,
        description="The type of response format. Currently only 'json_schema' is supported.",
    )
    json_schema: JsonSchemaDefinition = Field(
        ..., description="The JSON schema definition for structured output."
    )


class CompletionRequest(BaseModel):
    """
    Request for /completions.
    """

    model: str = Field(..., description="The model to use for the completion.")
    prompt: str = Field(..., description="The prompt to use for the completion.")
    max_tokens: Optional[int] = Field(
        default=256, description="The maximum number of tokens to generate."
    )
    temperature: Optional[float] = Field(
        default=1.0,
        ge=0.0,
        le=2.0,
        description="Controls randomness: lower values are more deterministic, higher values more creative.",
    )
    top_p: Optional[float] = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Controls diversity via nucleus sampling: 0.5 means half of all likelihood-weighted options are considered.",
    )
    stream: Optional[bool] = Field(
        default=False,
        description="Whether to stream the response as it's being generated.",
    )
    seed: Optional[int] = Field(
        default=None,
        description="If specified, our system will make a best effort to sample deterministically, such that repeated requests with the same seed and parameters should return the same result.",
    )
    top_k: Optional[int] = Field(
        default=None,
        ge=1,
        description="Limits the number of tokens considered for each step.",
    )
    frequency_penalty: Optional[float] = Field(
        default=None,
        ge=-2.0,
        le=2.0,
        description="Reduces the likelihood of repeating the same information verbatim.",
    )
    presence_penalty: Optional[float] = Field(
        default=None,
        ge=-2.0,
        le=2.0,
        description="Reduces the likelihood of talking about new topics.",
    )
    repetition_penalty: Optional[float] = Field(
        default=None,
        gt=0.0,
        lt=2.0,
        description="Reduces the likelihood of repetition of the same information.",
    )
    logit_bias: Optional[Dict[str, float]] = Field(
        default=None,
        description="Modify the likelihood of specified tokens appearing in the completion.",
    )
    top_logprobs: Optional[int] = Field(
        default=None,
        description="Include the log probabilities on the logprobs most likely tokens.",
    )
    min_p: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Minimum probability for a token to be considered.",
    )
    top_a: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Limits the number of tokens considered for each step based on their probability.",
    )
    user: Optional[str] = Field(
        default=None, description="A unique identifier representing your end-user."
    )


class CompletionChoice(BaseModel):
    """
    Represents a single completion alternative from the OpenRouter API.
    """

    text: str = Field(..., description="The generated text completion.")
    finish_reason: Optional[str] = Field(
        default=None, description="The reason the model stopped generating tokens."
    )
    index: Optional[int] = Field(
        default=None, description="The index of the choice in the list of choices."
    )
    logprobs: Optional[dict] = Field(
        default=None,
        description="Log probability information for the generated tokens.",
    )
    reasoning: Optional[Union[dict, str]] = Field(
        default=None, description="Reasoning information if the model supports it."
    )


class CompletionResponse(BaseModel):
    """
    Response from /completions.
    """

    id: str = Field(..., description="A unique identifier for the completion.")
    object: str = Field(
        ..., description="The object type, which is always 'text_completion'."
    )
    created: int = Field(
        ...,
        description="The Unix timestamp (in seconds) of when the completion was created.",
    )
    model: str = Field(..., description="The model used for the completion.")
    choices: List[CompletionChoice] = Field(
        ..., description="The list of completion choices."
    )
    provider: Optional[str] = Field(
        default=None, description="The provider of the model used."
    )
    usage: Optional[dict] = Field(
        default=None, description="Usage statistics for the completion request."
    )


class ChatCompletionRequest(BaseModel):
    """
    Request for /chat/completions.
    """

    model: str = Field(..., description="The model to use for the chat completion.")
    messages: List[Message] = Field(
        ..., description="A list of messages comprising the conversation so far."
    )
    temperature: Optional[float] = Field(
        default=1.0,
        ge=0.0,
        le=2.0,
        description="Controls randomness: lower values are more deterministic, higher values more creative.",
    )
    max_tokens: Optional[int] = Field(
        default=None, description="The maximum number of tokens to generate."
    )
    top_p: Optional[float] = Field(
        default=1.0,
        ge=0.0,
        le=1.0,
        description="Controls diversity via nucleus sampling: 0.5 means half of all likelihood-weighted options are considered.",
    )
    stream: Optional[bool] = Field(
        default=False,
        description="Whether to stream the response as it's being generated.",
    )
    seed: Optional[int] = Field(
        default=None,
        description="If specified, our system will make a best effort to sample deterministically, such that repeated requests with the same seed and parameters should return the same result.",
    )
    top_k: Optional[int] = Field(
        default=None,
        ge=1,
        description="Limits the number of tokens considered for each step.",
    )
    frequency_penalty: Optional[float] = Field(
        default=None,
        ge=-2.0,
        le=2.0,
        description="Reduces the likelihood of repeating the same information verbatim.",
    )
    presence_penalty: Optional[float] = Field(
        default=None,
        ge=-2.0,
        le=2.0,
        description="Reduces the likelihood of talking about new topics.",
    )
    repetition_penalty: Optional[float] = Field(
        default=None,
        gt=0.0,
        lt=2.0,
        description="Reduces the likelihood of repetition of the same information.",
    )
    logit_bias: Optional[Dict[str, float]] = Field(
        default=None,
        description="Modify the likelihood of specified tokens appearing in the completion.",
    )
    top_logprobs: Optional[int] = Field(
        default=None,
        description="Include the log probabilities on the logprobs most likely tokens.",
    )
    min_p: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Minimum probability for a token to be considered.",
    )
    top_a: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Limits the number of tokens considered for each step based on their probability.",
    )
    user: Optional[str] = Field(
        default=None, description="A unique identifier representing your end-user."
    )
    response_format: Optional[ResponseFormat] = Field(
        default=None,
        description="An object specifying the format that the model must output.",
    )


class ChatCompletionChoice(BaseModel):
    """
    Single generated message alternative.
    """

    index: int = Field(
        ..., description="The index of the choice in the list of choices."
    )
    message: Message = Field(..., description="The generated message.")
    finish_reason: Optional[str] = Field(
        default=None, description="The reason the model stopped generating tokens."
    )


class ChatCompletionResponse(BaseModel):
    """
    Response from /chat/completions.
    """

    id: str = Field(..., description="A unique identifier for the chat completion.")
    object: str = Field(
        ..., description="The object type, which is always 'chat.completion'."
    )
    created: int = Field(
        ...,
        description="The Unix timestamp (in seconds) of when the completion was created.",
    )
    model: str = Field(..., description="The model used for the chat completion.")
    choices: List[ChatCompletionChoice] = Field(
        ..., description="The list of completion choices."
    )


class GenerationResponse(BaseModel):
    """
    Response from /generations.
    """

    id: str = Field(..., description="A unique identifier for the generation.")
    total_cost: Optional[float] = Field(
        default=None, description="The total cost of the generation in credits."
    )
    created_at: str = Field(
        ..., description="The timestamp when the generation was created."
    )
    model: str = Field(..., description="The model used for the generation.")
    origin: Optional[str] = Field(
        default=None, description="The origin of the generation request."
    )
    usage: Optional[float] = Field(
        default=None, description="Usage information for the generation."
    )
    is_byok: Optional[bool] = Field(
        default=None, description="Whether this is a bring-your-own-key generation."
    )
    upstream_id: Optional[str] = Field(
        default=None, description="The upstream provider's generation ID."
    )
    cache_discount: Optional[float] = Field(
        default=None, description="The cache discount applied to the generation."
    )
    app_id: Optional[int] = Field(
        default=None, description="The application ID associated with the generation."
    )
    streamed: Optional[bool] = Field(
        default=None, description="Whether the generation was streamed."
    )
    cancelled: Optional[bool] = Field(
        default=None, description="Whether the generation was cancelled."
    )
    provider_name: Optional[str] = Field(
        default=None, description="The name of the provider used for the generation."
    )
    latency: Optional[float] = Field(
        default=None, description="The latency of the generation in seconds."
    )
    moderation_latency: Optional[float] = Field(
        default=None, description="The moderation latency in seconds."
    )
    generation_time: Optional[float] = Field(
        default=None, description="The total generation time in seconds."
    )
    finish_reason: Optional[str] = Field(
        default=None, description="The reason the generation finished."
    )
    native_finish_reason: Optional[str] = Field(
        default=None, description="The native finish reason from the provider."
    )
    tokens_prompt: Optional[int] = Field(
        default=None, description="The number of tokens in the prompt."
    )
    tokens_completion: Optional[int] = Field(
        default=None, description="The number of tokens in the completion."
    )
    native_tokens_prompt: Optional[int] = Field(
        default=None, description="The native token count for the prompt."
    )
    native_tokens_completion: Optional[int] = Field(
        default=None, description="The native token count for the completion."
    )
    native_tokens_reasoning: Optional[int] = Field(
        default=None, description="The native token count for reasoning."
    )
    native_tokens_cached: Optional[int] = Field(
        default=None, description="The number of cached tokens."
    )
    num_media_prompt: Optional[int] = Field(
        default=None, description="The number of media items in the prompt."
    )
    num_media_completion: Optional[int] = Field(
        default=None, description="The number of media items in the completion."
    )
    num_search_results: Optional[int] = Field(
        default=None, description="The number of search results used."
    )
