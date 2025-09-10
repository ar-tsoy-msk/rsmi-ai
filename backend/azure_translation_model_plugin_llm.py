from livekit.agents import llm
from livekit.agents.llm import ChatContext, ChatChunk, ChoiceDelta, CompletionUsage
from typing import AsyncIterator
import asyncio
import logging
logger = logging.getLogger(__name__)
import time

class PassThroughLLM(llm.LLM):
    """
    Simple pass-through LLM that directly outputs the user's translated text
    without any processing. Useful for translation-only pipelines.
    """
    
    def __init__(self):
        super().__init__()
    
    def chat(
        self,
        *,
        chat_ctx: ChatContext,
        tools=None,
        conn_options=None,
        **kwargs
    ) -> "PassThroughLLMStream":
        return PassThroughLLMStream(
            llm=self,
            chat_ctx=chat_ctx,
            conn_options=conn_options or {},
        )

class PassThroughLLMStream(llm.LLMStream):
    """Stream that immediately returns the last user message"""
    
    def __init__(self, llm, chat_ctx: ChatContext, conn_options):
        super().__init__(
            llm=llm,
            chat_ctx=chat_ctx,
            tools=[],
            conn_options=conn_options
        )
    
    async def _run(self) -> None:
        """Extract last user message and stream it back"""
        try:
            # Convert ChatContext to message list
            # Use the internal method that ChatContext provides
            messages = []
            try:
                # Try to access the internal messages
                if hasattr(self._chat_ctx, '_messages'):
                    messages = self._chat_ctx._messages
                elif hasattr(self._chat_ctx, 'messages'):
                    messages = self._chat_ctx.messages
                else:
                    # Fallback: convert to provider format and extract
                    converted, _ = self._chat_ctx.to_provider_format(format="openai")
                    messages = converted
            except Exception as e:
                logger.error(f"Failed to extract messages from ChatContext: {e}")
                # Last resort: try to get raw messages
                messages = list(self._chat_ctx)
            
            # Find the last user message
            last_user_msg = None
            for msg in reversed(messages):
                # Handle both dict format and ChatMessage objects
                if isinstance(msg, dict):
                    if msg.get("role") == "user":
                        last_user_msg = msg.get("content", "")
                        break
                elif hasattr(msg, 'role') and msg.role == "user":
                    last_user_msg = msg.content if hasattr(msg, 'content') else str(msg)
                    break
            
            if not last_user_msg:
                logger.warning("No user message found in chat context")
                # Send empty response to prevent pipeline from hanging
                chunk_id = f"passthrough_{int(time.time() * 1000)}"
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
                return
            
            # Generate a unique chunk ID
            chunk_id = f"passthrough_{int(time.time() * 1000)}"
            
            # Get the text content
            text = str(last_user_msg)
            logger.info(f"PassThroughLLM relaying: '{text}'")
            append_to_file("testingScript.txt", text)
            
            # Option A: Stream word by word (more natural for TTS)
            words = text.split()
            # for i, word in enumerate(words):
            #     content = word if i == len(words) - 1 else word + " "
            #     chunk = ChatChunk(
            #         id=chunk_id,
            #         delta=ChoiceDelta(
            #             role="assistant",
            #             content=content
            #         )
            #     )
            #     self._event_ch.send_nowait(chunk)
            #     await asyncio.sleep(0.01)  # Small delay between words
            
            # Option B: Send all at once (faster, but less natural)
            await asyncio.sleep(0.1)
            chunk = ChatChunk(
                id=chunk_id,
                delta=ChoiceDelta(
                    role="assistant",
                    content=text
                )
            )
            self._event_ch.send_nowait(chunk)
            
            # Send usage stats (required by pipeline)
            word_count = len(words)
            usage_chunk = ChatChunk(
                id=chunk_id,
                usage=CompletionUsage(
                    completion_tokens=word_count,
                    prompt_tokens=word_count,
                    prompt_cached_tokens=0,
                    total_tokens=word_count * 2,
                )
            )
            self._event_ch.send_nowait(usage_chunk)
            
        except Exception as e:
            logger.error(f"Error in PassThroughLLM: {e}", exc_info=True)
            # Send empty usage to prevent pipeline hang
            chunk_id = f"passthrough_error_{int(time.time() * 1000)}"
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
            raise


def append_to_file(file_path, string_to_append):
    """
    Opens the text file at file_path, appends string_to_append to the end,
    and saves the file.

    :param file_path: str, path to the text file
    :param string_to_append: str, string to append to the file
    """
    try:
        # Open the file in append mode ('a')encoding='utf-8'
        with open(file_path, 'a',encoding='utf-8') as file:
            # Append the given string, followed by a newline
            file.write(string_to_append + '\n')
        print("String appended successfully.")
    except FileNotFoundError:
        print(f"Error: The file '{file_path}' does not exist.")
    except Exception as e:
        print(f"An error occurred: {e}")


