import os
from langchain_aws import ChatBedrockConverse

def get_llm(max_token: int=1024, temperature: float=0.3):
    return ChatBedrockConverse(
        model=os.getenv('BEDROCK_MODEL_ID'),
        region_name=os.getenv('AWS_DEFAULT_REGION'),
        credentials_profile_name='my-bedrock',
        max_tokens=max_token,
        temperature=temperature
    )