# from livekit.agents import llm
# from livekit.agents.llm import ChatContext, ChatChunk, ChoiceDelta, CompletionUsage
# from typing import AsyncIterator
# import asyncio
# import logging
# logger = logging.getLogger(__name__)
# import time

# class PassThroughLLM(llm.LLM):
#     """
#     Simple pass-through LLM that directly outputs the user's translated text
#     without any processing. Useful for translation-only pipelines.
#     """
    
#     def __init__(self):
#         super().__init__()
    
#     def chat(
#         self,
#         *,
#         chat_ctx: ChatContext,
#         tools=None,
#         conn_options=None,
#         **kwargs
#     ) -> "PassThroughLLMStream":
#         return PassThroughLLMStream(
#             llm=self,
#             chat_ctx=chat_ctx,
#             conn_options=conn_options or {},
#         )

# class PassThroughLLMStream(llm.LLMStream):
#     """Stream that immediately returns the last user message"""
    
#     def __init__(self, llm, chat_ctx: ChatContext, conn_options):
#         super().__init__(
#             llm=llm,
#             chat_ctx=chat_ctx,
#             tools=[],
#             conn_options=conn_options
#         )
    
#     async def _run(self) -> None:
#         """Extract last user message and stream it back"""
#         try:
#             # Convert ChatContext to message list
#             # Use the internal method that ChatContext provides
#             messages = []
#             try:
#                 # Try to access the internal messages
#                 if hasattr(self._chat_ctx, '_messages'):
#                     messages = self._chat_ctx._messages
#                 elif hasattr(self._chat_ctx, 'messages'):
#                     messages = self._chat_ctx.messages
#                 else:
#                     # Fallback: convert to provider format and extract
#                     converted, _ = self._chat_ctx.to_provider_format(format="openai")
#                     messages = converted
#             except Exception as e:
#                 logger.error(f"Failed to extract messages from ChatContext: {e}")
#                 # Last resort: try to get raw messages
#                 messages = list(self._chat_ctx)
            
#             # Find the last user message
#             last_user_msg = None
#             for msg in reversed(messages):
#                 # Handle both dict format and ChatMessage objects
#                 if isinstance(msg, dict):
#                     if msg.get("role") == "user":
#                         last_user_msg = msg.get("content", "")
#                         break
#                 elif hasattr(msg, 'role') and msg.role == "user":
#                     last_user_msg = msg.content if hasattr(msg, 'content') else str(msg)
#                     break
            
#             if not last_user_msg:
#                 logger.warning("No user message found in chat context")
#                 # Send empty response to prevent pipeline from hanging
#                 chunk_id = f"passthrough_{int(time.time() * 1000)}"
#                 usage_chunk = ChatChunk(
#                     id=chunk_id,
#                     usage=CompletionUsage(
#                         completion_tokens=0,
#                         prompt_tokens=0,
#                         prompt_cached_tokens=0,
#                         total_tokens=0,
#                     )
#                 )
#                 self._event_ch.send_nowait(usage_chunk)
#                 return
            
#             # Generate a unique chunk ID
#             chunk_id = f"passthrough_{int(time.time() * 1000)}"
            
#             # Get the text content
#             text = str(last_user_msg)
#             logger.info(f"PassThroughLLM relaying: '{text}'")

#             # append_to_file("testingScript.txt", text)
            
#             # Option A: Stream word by word (more natural for TTS)
#             words = text.split()
#             # for i, word in enumerate(words):
#             #     content = word if i == len(words) - 1 else word + " "
#             #     chunk = ChatChunk(
#             #         id=chunk_id,
#             #         delta=ChoiceDelta(
#             #             role="assistant",
#             #             content=content
#             #         )
#             #     )
#             #     self._event_ch.send_nowait(chunk)
#             #     await asyncio.sleep(0.01)  # Small delay between words
            
#             # Option B: Send all at once (faster, but less natural)
#             # await asyncio.sleep(0.1)
#             chunk = ChatChunk(
#                 id=chunk_id,
#                 delta=ChoiceDelta(
#                     role="assistant",
#                     content=text
#                 )
#             )
#             self._event_ch.send_nowait(chunk)
            
#             # Send usage stats (required by pipeline)
#             word_count = len(words)
#             usage_chunk = ChatChunk(
#                 id=chunk_id,
#                 usage=CompletionUsage(
#                     completion_tokens=word_count,
#                     prompt_tokens=word_count,
#                     prompt_cached_tokens=0,
#                     total_tokens=word_count * 2,
#                 )
#             )
#             self._event_ch.send_nowait(usage_chunk)
            
#         except Exception as e:
#             logger.error(f"Error in PassThroughLLM: {e}", exc_info=True)
#             # Send empty usage to prevent pipeline hang
#             chunk_id = f"passthrough_error_{int(time.time() * 1000)}"
#             usage_chunk = ChatChunk(
#                 id=chunk_id,
#                 usage=CompletionUsage(
#                     completion_tokens=0,
#                     prompt_tokens=0,
#                     prompt_cached_tokens=0,
#                     total_tokens=0,
#                 )
#             )
#             self._event_ch.send_nowait(usage_chunk)
#             raise


# def append_to_file(file_path, string_to_append):
#     """
#     Opens the text file at file_path, appends string_to_append to the end,
#     and saves the file.

#     :param file_path: str, path to the text file
#     :param string_to_append: str, string to append to the file
#     """
#     try:
#         # Open the file in append mode ('a')encoding='utf-8'
#         with open(file_path, 'a',encoding='utf-8') as file:
#             # Append the given string, followed by a newline
#             file.write(string_to_append + '\n')
#         print("String appended successfully.")
#     except FileNotFoundError:
#         print(f"Error: The file '{file_path}' does not exist.")
#     except Exception as e:
#         print(f"An error occurred: {e}")


# from livekit.agents import llm
# from livekit.agents.llm import ChatContext, ChatChunk, ChoiceDelta, CompletionUsage
# from typing import AsyncIterator
# import asyncio
# import logging
# from openai import AsyncAzureOpenAI
# import os

# logger = logging.getLogger(__name__)
# import time

# class AzureOpenAILLM(llm.LLM):
#     """
#     Azure OpenAI LLM implementation using GPT-4o mini.
#     """
    
#     def __init__(
#         self,
#         api_key: str = None,
#         azure_endpoint: str = None,
#         api_version: str = "2025-04-01-preview",
#         deployment_name: str = "gpt-4o-mini",
#         temperature: float = 0.0,
#         max_tokens: int = 1000,
#     ):
#         super().__init__()
#         self.api_key = api_key or os.getenv("AZURE_OPENAI_API_KEY")
#         self.azure_endpoint = azure_endpoint or os.getenv("AZURE_OPENAI_ENDPOINT")
#         self.api_version = api_version
#         self.deployment_name = deployment_name
#         self.temperature = temperature
#         self.max_tokens = max_tokens
#         self.system_prompt = """You are a translation validator. Your ONLY job is to output the corrected translation.

#         CRITICAL RULES:
#         - Output ONLY the translation text
#         - NO greetings, NO explanations, NO comments
#         - NO phrases like "here is", "the translation is", etc.
#         - If translation is correct: output it exactly as-is
#         - If translation has errors: output ONLY the corrected version

#         Input format:
#         User said in [source_lang]: "[original]"
#         Translation in [target_lang]: "[translation]"

#         Output: [translation only]

#         EXAMPLES:

#         Input:
#         User said in zh-CN: "你好"
#         Translation in en: "Hello"

#         Output:
#         Hello

#         ---

#         Input:
#         User said in zh-CN: "我想预订房间"
#         Translation in en: "I want book room"

#         Output:
#         I want to book a room

#         ---

#         Input:
#         User said in es: "¿Cómo estás?"
#         Translation in en: "How are you?"

#         Output:
#         How are you?

#         ---

#         REMEMBER: Output ONLY the translation. Nothing else. No explanations."""
        
#         if not self.api_key or not self.azure_endpoint:
#             raise ValueError("Azure OpenAI API key and endpoint must be provided")
        
#         self.client = AsyncAzureOpenAI(
#             api_key=self.api_key,
#             api_version=self.api_version,
#             azure_endpoint=self.azure_endpoint
#         )
        
#         logger.info(
#             f"Initialized Azure OpenAI LLM: "
#             f"endpoint={self.azure_endpoint}, "
#             f"deployment={self.deployment_name}"
#         )
    
#     def chat(
#         self,
#         *,
#         chat_ctx: ChatContext,
#         tools=None,
#         conn_options=None,
#         **kwargs
#     ) -> "AzureOpenAILLMStream":
#         return AzureOpenAILLMStream(
#             llm=self,
#             chat_ctx=chat_ctx,
#             tools=tools or [],
#             conn_options=conn_options or {},
#             temperature=kwargs.get("temperature", self.temperature),
#             max_tokens=kwargs.get("max_tokens", self.max_tokens),
#         )


# class AzureOpenAILLMStream(llm.LLMStream):
#     """Stream that processes messages through Azure OpenAI GPT-4o mini"""
    
#     def __init__(
#         self,
#         llm: AzureOpenAILLM,
#         chat_ctx: ChatContext,
#         tools,
#         conn_options,
#         temperature: float,
#         max_tokens: int,
#     ):
#         super().__init__(
#             llm=llm,
#             chat_ctx=chat_ctx,
#             tools=tools,
#             conn_options=conn_options
#         )
#         self.temperature = temperature
#         self.max_tokens = max_tokens
#         self._llm = llm
    
#     async def _run(self) -> None:
#         """Process chat context through Azure OpenAI"""
#         try:
#             # Convert ChatContext to OpenAI format
#             messages = self._prepare_messages()
            
#             if not messages:
#                 logger.warning("No messages to process")
#                 self._send_empty_usage()
#                 return
            
#             logger.info(f"Sending {len(messages)} messages to Azure OpenAI")
#             logger.debug(f"Last user message: {messages[-1] if messages else 'None'}")
            
#             # Call Azure OpenAI with streaming
#             response = await self._llm.client.chat.completions.create(
#                 model=self._llm.deployment_name,
#                 messages=messages,
#                 temperature=self.temperature,
#                 max_tokens=self.max_tokens,
#                 stream=True,
#             )
            
#             # Stream the response
#             chunk_id = f"azure_{int(time.time() * 1000)}"
#             full_content = ""
#             completion_tokens = 0
            
#             async for chunk in response:
#                 if not chunk.choices:
#                     continue
                
#                 choice = chunk.choices[0]
                
#                 # Handle content delta
#                 if choice.delta and choice.delta.content:
#                     content = choice.delta.content
#                     full_content += content
#                     completion_tokens += 1
                    
#                     # Send content chunk
#                     chat_chunk = ChatChunk(
#                         id=chunk_id,
#                         delta=ChoiceDelta(
#                             role="assistant",
#                             content=content
#                         )
#                     )
#                     self._event_ch.send_nowait(chat_chunk)
                
#                 # Handle finish reason
#                 if choice.finish_reason:
#                     logger.info(f"Azure OpenAI response complete: {choice.finish_reason}")
            
#             logger.info(f"Generated response: '{full_content}'")
            
#             # Send usage statistics
#             prompt_tokens = self._estimate_tokens(messages)
#             usage_chunk = ChatChunk(
#                 id=chunk_id,
#                 usage=CompletionUsage(
#                     completion_tokens=completion_tokens,
#                     prompt_tokens=prompt_tokens,
#                     prompt_cached_tokens=0,
#                     total_tokens=prompt_tokens + completion_tokens,
#                 )
#             )
#             self._event_ch.send_nowait(usage_chunk)
            
#         except Exception as e:
#             logger.error(f"Error in AzureOpenAILLM: {e}", exc_info=True)
#             self._send_empty_usage()
#             raise
    
#     def _prepare_messages(self) -> list:
#         """Convert ChatContext to OpenAI message format"""
#         messages = []
        
#         try:
#             # Try to get messages using to_provider_format
#             converted, _ = self._chat_ctx.to_provider_format(format="openai")
#             logger.debug(f"Successfully converted {len(converted)} messages using to_provider_format")
#             return converted
#         except Exception as e:
#             logger.warning(f"Failed to use to_provider_format: {e}, trying alternative")
        
#         # Fallback: manual extraction
#         try:
#             if hasattr(self._chat_ctx, '_messages'):
#                 raw_messages = self._chat_ctx._messages
#             elif hasattr(self._chat_ctx, 'messages'):
#                 raw_messages = self._chat_ctx.messages
#             else:
#                 raw_messages = list(self._chat_ctx)
            
#             for msg in raw_messages:
#                 if isinstance(msg, dict):
#                     messages.append(msg)
#                 elif hasattr(msg, 'role') and hasattr(msg, 'content'):
#                     messages.append({
#                         "role": msg.role,
#                         "content": msg.content
#                     })
#                 else:
#                     logger.warning(f"Unknown message format: {type(msg)}")
            
#             logger.debug(f"Manually extracted {len(messages)} messages")
#             return messages
            
#         except Exception as e:
#             logger.error(f"Failed to extract messages: {e}")
#             return []
    
#     def _estimate_tokens(self, messages: list) -> int:
#         """Rough estimation of token count"""
#         total = 0
#         for msg in messages:
#             content = msg.get("content", "")
#             # Rough estimate: ~4 chars per token
#             total += len(str(content)) // 4
#         return total
    
#     def _send_empty_usage(self):
#         """Send empty usage stats to prevent pipeline hang"""
#         chunk_id = f"azure_error_{int(time.time() * 1000)}"
#         usage_chunk = ChatChunk(
#             id=chunk_id,
#             usage=CompletionUsage(
#                 completion_tokens=0,
#                 prompt_tokens=0,
#                 prompt_cached_tokens=0,
#                 total_tokens=0,
#             )
#         )
#         self._event_ch.send_nowait(usage_chunk)


# def append_to_file(file_path, string_to_append):
#     """
#     Opens the text file at file_path, appends string_to_append to the end,
#     and saves the file.
#     """
#     try:
#         with open(file_path, 'a', encoding='utf-8') as file:
#             file.write(string_to_append + '\n')
#         print("String appended successfully.")
#     except FileNotFoundError:
#         print(f"Error: The file '{file_path}' does not exist.")
#     except Exception as e:
#         print(f"An error occurred: {e}")


from livekit.agents import llm
from livekit.agents.llm import ChatContext, ChatChunk, ChoiceDelta, CompletionUsage
from typing import AsyncIterator
import asyncio
import logging
from openai import AsyncAzureOpenAI
import os
import json
import re

logger = logging.getLogger(__name__)
import time

class AzureOpenAILLM(llm.LLM):
    """
    Azure OpenAI LLM implementation for translation validation.
    Enforces JSON-only output.
    """
    
    def __init__(
        self,
        api_key: str = None,
        azure_endpoint: str = None,
        api_version: str = "2025-04-01-preview",
        deployment_name: str = "gpt-4o-mini",
        temperature: float = 0.0,
        max_tokens: int = 150,
        # system_prompt: str = None,
    ):
        super().__init__()
        self.api_key = api_key or os.getenv("AZURE_OPENAI_API_KEY")
        self.azure_endpoint = azure_endpoint or os.getenv("AZURE_OPENAI_ENDPOINT")
        self.api_version = api_version
        self.deployment_name = deployment_name
        self.temperature = temperature
        self.max_tokens = max_tokens
        
#         self.system_prompt =  """You are a translation validator that outputs ONLY valid json.

# MANDATORY RULES:
# 1. Output MUST be valid JSON
# 2. Output MUST use this exact format: {"translation": "text"}
# 3. NO text before the JSON
# 4. NO text after the JSON
# 5. NO explanations or comments
# 6. NO conversational responses

# YOUR TASK:
# - Receive: User said in [lang]: "[original]" Translation in [lang]: "[translation]"
# - Validate: Check if translation is accurate
# - Correct: Fix any errors if present
# - Output: {"translation": "corrected or validated text"}

# EXAMPLES (your output for each):

# User said in zh-CN: "你好"
# Translation in en: "Hello"
# YOUR OUTPUT: {"translation": "Hello"}

# User said in zh-CN: "我想预订一个房间"
# Translation in en: "I want book room"
# YOUR OUTPUT: {"translation": "I want to book a room"}

# User said in es: "¿Cómo estás?"
# Translation in en: "How are you?"
# YOUR OUTPUT: {"translation": "How are you?"}

# User said in fr: "Je voudrais un café"
# Translation in en: "I would like coffee"
# YOUR OUTPUT: {"translation": "I would like a coffee"}

# User said in de: "Guten Morgen"
# Translation in en: "Good morning"
# YOUR OUTPUT: {"translation": "Good morning"}

# CRITICAL REMINDER:
# - Your response MUST be ONLY the JSON object
# - Start with { and end with }
# - No other text allowed"""
        
        if not self.api_key or not self.azure_endpoint:
            raise ValueError("Azure OpenAI API key and endpoint must be provided")
        
        self.client = AsyncAzureOpenAI(
            api_key=self.api_key,
            api_version=self.api_version,
            azure_endpoint=self.azure_endpoint
        )
        
        logger.info(
            f"Initialized Azure OpenAI LLM for translation validation: "
            f"endpoint={self.azure_endpoint}, "
            f"deployment={self.deployment_name}"
        )
    
    def chat(
        self,
        *,
        chat_ctx: ChatContext,
        tools=None,
        conn_options=None,
        **kwargs
    ) -> "AzureOpenAILLMStream":
        return AzureOpenAILLMStream(
            llm=self,
            chat_ctx=chat_ctx,
            tools=tools or [],
            conn_options=conn_options or {},
            temperature=kwargs.get("temperature", self.temperature),
            max_tokens=kwargs.get("max_tokens", self.max_tokens),
        )


class AzureOpenAILLMStream(llm.LLMStream):
    """Stream that validates translations through Azure OpenAI GPT-4o mini"""
    
    def __init__(
        self,
        llm: AzureOpenAILLM,
        chat_ctx: ChatContext,
        tools,
        conn_options,
        temperature: float,
        max_tokens: int,
    ):
        super().__init__(
            llm=llm,
            chat_ctx=chat_ctx,
            tools=tools,
            conn_options=conn_options
        )
        self.temperature = temperature
        self.max_tokens = max_tokens
        self._llm = llm
    
    def _extract_translation_from_json(self, text: str) -> str:
        """
        Extract translation from JSON response with aggressive error handling.
        """
        text = text.strip()
        logger.debug(f"Attempting to parse: '{text}'")
        
        # Remove markdown code blocks if present
        text = re.sub(r'```json\s*', '', text)
        text = re.sub(r'```\s*', '', text)
        text = text.strip()
        
        # Try direct JSON parsing
        try:
            data = json.loads(text)
            translation = data.get("translation", "")
            if translation:
                logger.info(f"✅ Successfully parsed JSON: '{translation}'")
                return translation
        except json.JSONDecodeError:
            logger.warning("Direct JSON parse failed, trying regex extraction")
        
        # Try regex to find JSON object
        try:
            json_match = re.search(r'\{\s*"translation"\s*:\s*"([^"]+)"\s*\}', text)
            if json_match:
                translation = json_match.group(1)
                logger.info(f"✅ Extracted via regex: '{translation}'")
                return translation
        except Exception as e:
            logger.warning(f"Regex extraction failed: {e}")
        
        # Try to find anything between {"translation": and }
        try:
            match = re.search(r'"translation"\s*:\s*"([^"]*)"', text)
            if match:
                translation = match.group(1)
                logger.info(f"✅ Extracted translation value: '{translation}'")
                return translation
        except Exception as e:
            logger.warning(f"Value extraction failed: {e}")
        
        # Last resort: return cleaned text
        logger.error(f"All JSON parsing failed, returning cleaned text")
        # Remove common non-translation text
        cleaned = re.sub(r'(Your translations? (is|are) (correct|accurate)|If you have|Feel free|Let me know).*', '', text, flags=re.IGNORECASE)
        cleaned = cleaned.strip().strip('"\'{}')
        return cleaned if cleaned else text
    
    async def _run(self) -> None:
        """Process chat context through Azure OpenAI"""
        try:
            messages = self._prepare_messages()
            
            if not messages:
                logger.warning("No messages to process")
                self._send_empty_usage()
                return
            
            logger.info(f"🔍 Validating translation with Azure OpenAI (JSON mode)")
            
            # ⭐ Force JSON output mode
            response = await self._llm.client.chat.completions.create(
                model=self._llm.deployment_name,
                messages=messages,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                response_format={"type": "json_object"},  # ⭐ Force JSON
                stream=True,
            )
            
            chunk_id = f"azure_{int(time.time() * 1000)}"
            full_content = ""
            completion_tokens = 0
            
            # Collect full response (can't parse partial JSON)
            async for chunk in response:
                if not chunk.choices:
                    continue
                
                choice = chunk.choices[0]
                
                if choice.delta and choice.delta.content:
                    content = choice.delta.content
                    full_content += content
                    completion_tokens += 1
                
                if choice.finish_reason:
                    logger.info(f"Response complete: {choice.finish_reason}")
            
            logger.info(f"📄 Raw LLM output: '{full_content}'")
            
            # ⭐ Extract translation from JSON
            validated_translation = self._extract_translation_from_json(full_content)
            
            if not validated_translation or validated_translation == full_content:
                logger.warning("Failed to extract clean translation, using raw output")
            
            logger.info(f"✅ Final validated translation: '{validated_translation}'")
            # validated_translation = json.loads(validated_translation)
            
            # ⭐ Stream the validated translation word-by-word to TTS
            words = validated_translation.split()
            for i, word in enumerate(words):
                content = word if i == len(words) - 1 else word + " "
                chat_chunk = ChatChunk(
                    id=chunk_id,
                    delta=ChoiceDelta(
                        role="assistant",
                        content=content
                    )
                )
                self._event_ch.send_nowait(chat_chunk)
                await asyncio.sleep(0.01)
            
            # Send usage statistics
            prompt_tokens = self._estimate_tokens(messages)
            usage_chunk = ChatChunk(
                id=chunk_id,
                usage=CompletionUsage(
                    completion_tokens=completion_tokens,
                    prompt_tokens=prompt_tokens,
                    prompt_cached_tokens=0,
                    total_tokens=prompt_tokens + completion_tokens,
                )
            )
            self._event_ch.send_nowait(usage_chunk)
            
        except Exception as e:
            logger.error(f"❌ Error in translation validation: {e}", exc_info=True)
            self._send_empty_usage()
            raise
    
    def _prepare_messages(self) -> list:
        """Convert ChatContext to OpenAI message format"""
        messages = []
        
        try:
            converted, _ = self._chat_ctx.to_provider_format(format="openai")
            
            has_system = any(msg.get("role") == "system" for msg in converted)
            
            if not has_system:
                messages.append({
                    "role": "system",
                    "content": self._llm.system_prompt
                })
            
            messages.extend(converted)
            return messages
            
        except Exception as e:
            logger.warning(f"Failed to use to_provider_format: {e}")
        
        try:
            if hasattr(self._chat_ctx, '_messages'):
                raw_messages = self._chat_ctx._messages
            elif hasattr(self._chat_ctx, 'messages'):
                raw_messages = self._chat_ctx.messages
            else:
                raw_messages = list(self._chat_ctx)
            
            has_system = False
            temp_messages = []
            
            for msg in raw_messages:
                if isinstance(msg, dict):
                    if msg.get("role") == "system":
                        has_system = True
                    temp_messages.append(msg)
                elif hasattr(msg, 'role') and hasattr(msg, 'content'):
                    if msg.role == "system":
                        has_system = True
                    temp_messages.append({
                        "role": msg.role,
                        "content": msg.content
                    })
            
            if not has_system:
                messages.append({
                    "role": "system",
                    "content": self._llm.system_prompt
                })
            
            messages.extend(temp_messages)
            return messages
            
        except Exception as e:
            logger.error(f"Failed to extract messages: {e}")
            return []
    
    def _estimate_tokens(self, messages: list) -> int:
        """Rough estimation of token count"""
        total = 0
        for msg in messages:
            content = msg.get("content", "")
            total += len(str(content)) // 4
        return total
    
    def _send_empty_usage(self):
        """Send empty usage stats to prevent pipeline hang"""
        chunk_id = f"azure_error_{int(time.time() * 1000)}"
        usage_chunk = ChatChunk(
            id=chunk_id,
            usage=CompletionUsage(
                completion_tokens=0,
                prompt_tokens=0,
                prompt_cached_tokens=0,
                total_tokens=0,
            )
        )
        self._event_ch.send_nowait(usage_chunk)