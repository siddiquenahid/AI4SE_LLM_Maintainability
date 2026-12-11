from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

from typing_extensions import assert_never

from ..handoffs import Handoff
from ..run_context import RunContextWrapper, TContext
from ..tool import FunctionTool
from ..tool_context import ToolContext
from .agent import RealtimeAgent
from .config import RealtimeUserInput
from .events import (
    RealtimeAgentEndEvent,
    RealtimeAgentStartEvent,
    RealtimeAudio,
    RealtimeAudioEnd,
    RealtimeAudioInterrupted,
    RealtimeError,
    RealtimeEventInfo,
    RealtimeHistoryAdded,
    RealtimeHistoryUpdated,
    RealtimeRawModelEvent,
    RealtimeSessionEvent,
    RealtimeToolEnd,
    RealtimeToolStart,
)
from .items import InputAudio, InputText, RealtimeItem
from .model import RealtimeModel, RealtimeModelConfig, RealtimeModelListener
from .model_events import (
    RealtimeModelEvent,
    RealtimeModelInputAudioTranscriptionCompletedEvent,
    RealtimeModelToolCallEvent,
)


class RealtimeSession(RealtimeModelListener):
    """A connection to a realtime model. It streams events from the model to you, and allows you to
    send messages and audio to the model.

    Example:
        ```python
        runner = RealtimeRunner(agent)
        async with await runner.run() as session:
            # Send messages
            await session.send_message("Hello")
            await session.send_audio(audio_bytes)

            # Stream events
            async for event in session:
                if event.type == "audio":
                    # Handle audio event
                    pass
        ```
    """

    def __init__(
        self,
        model: RealtimeModel,
        agent: RealtimeAgent,
        context: TContext | None,
        model_config: RealtimeModelConfig | None = None,
    ) -> None:
        """Initialize the session.

        Args:
            model: The model to use.
            agent: The current agent.
            context_wrapper: The context wrapper.
            event_info: Event info object.
            history: The conversation history.
            model_config: Model configuration.
        """
        self._model = model
        self._current_agent = agent
        self._context_wrapper = RunContextWrapper(context)
        self._event_info = RealtimeEventInfo(context=self._context_wrapper)
        self._history: list[RealtimeItem] = []
        self._model_config = model_config or {}
        self._event_queue: asyncio.Queue[RealtimeSessionEvent] = asyncio.Queue()
        self._closed = False
        self._background_task: asyncio.Task[None] | None = None

    async def __aenter__(self) -> RealtimeSession:
        """Start the session by connecting to the model. After this, you will be able to stream
        events from the model and send messages and audio to the model.
        """
        # Add ourselves as a listener
        self._model.add_listener(self)

        # Connect to the model
        await self._model.connect(self._model_config)

        # Emit initial history update
        await self._put_event(
            RealtimeHistoryUpdated(
                history=self._history,
                info=self._event_info,
            )
        )

        return self

    async def enter(self) -> RealtimeSession:
        """Enter the async context manager. We strongly recommend using the async context manager
        pattern instead of this method. If you use this, you need to manually call `close()` when
        you are done.
        """
        return await self.__aenter__()

    async def __aexit__(self, _exc_type: Any, _exc_val: Any, _exc_tb: Any) -> None:
        """End the session."""
        await self.close()

    async def __aiter__(self) -> AsyncIterator[RealtimeSessionEvent]:
        """Iterate over events from the session."""
        while not self._closed:
            try:
                event = await self._event_queue.get()
                yield event
            except asyncio.CancelledError:
                break

    async def close(self) -> None:
        """Close the session."""
        self._closed = True
        self._model.remove_listener(self)
        await self._model.close()

        # Cancel any background tasks
        if self._background_task and not self._background_task.done():
            self._background_task.cancel()
            try:
                await self._background_task
            except asyncio.CancelledError:
                pass

    async def send_message(self, message: RealtimeUserInput) -> None:
        """Send a message to the model."""
        await self._model.send_message(message)

    async def send_audio(self, audio: bytes, *, commit: bool = False) -> None:
        """Send a raw audio chunk to the model."""
        await self._model.send_audio(audio, commit=commit)

    async def interrupt(self) -> None:
        """Interrupt the model."""
        await self._model.interrupt()

    async def on_event(self, event: RealtimeModelEvent) -> None:
        await self._put_event(RealtimeRawModelEvent(data=event, info=self._event_info))

        if event.type == "error":
            await self._put_event(RealtimeError(info=self._event_info, error=event.error))
        elif event.type == "function_call":
            # Handle tool calls in the background to avoid blocking event stream
            self._background_task = asyncio.create_task(self._handle_tool_call(event))
        elif event.type == "audio":
            await self._put_event(RealtimeAudio(info=self._event_info, audio=event))
        elif event.type == "audio_interrupted":
            await self._put_event(RealtimeAudioInterrupted(info=self._event_info))
        elif event.type == "audio_done":
            await self._put_event(RealtimeAudioEnd(info=self._event_info))
        elif event.type == "conversation.item.input_audio_transcription.completed":
            self._history = self._get_new_history(self._history, event)
            await self._put_event(
                RealtimeHistoryUpdated(info=self._event_info, history=self._history)
            )
        elif event.type == "transcript_delta":
            # TODO (rm) Add guardrails
            pass
        elif event.type == "item_updated":
            v1 = not any(v4.item_id == event.item.item_id for v4 in self._history)
            self._history = self._get_new_history(self._history, event.item)
            if v1:
                v2 = next(
                    v5 for v5 in self._history if v5.item_id == event.item.item_id
                )
                await self._put_event(RealtimeHistoryAdded(info=self._event_info, item=v2))
            else:
                await self._put_event(
                    RealtimeHistoryUpdated(info=self._event_info, history=self._history)
                )
        elif event.type == "item_deleted":
            v3 = event.item_id
            self._history = [v6 for v6 in self._history if v6.item_id != v3]
            await self._put_event(
                RealtimeHistoryUpdated(info=self._event_info, history=self._history)
            )
        elif event.type == "connection_status":
            pass
        elif event.type == "turn_started":
            await self._put_event(
                RealtimeAgentStartEvent(
                    agent=self._current_agent,
                    info=self._event_info,
                )
            )
        elif event.type == "turn_ended":
            await self._put_event(
                RealtimeAgentEndEvent(
                    agent=self._current_agent,
                    info=self._event_info,
                )
            )
        elif event.type == "other":
            pass
        else:
            assert_never(event)

    async def _put_event(self, event: RealtimeSessionEvent) -> None:
        """Put an event into the queue."""
        await self._event_queue.put(event)

    async def _handle_tool_call(self, event: RealtimeModelToolCallEvent) -> None:
        """Handle a tool call event."""
        v7 = await self._current_agent.get_all_tools(self._context_wrapper)
        v8 = {v13.name: v13 for v13 in v7 if isinstance(v13, FunctionTool)}
        v9 = {v14.name: v14 for v14 in v7 if isinstance(v14, Handoff)}

        if event.name in v8:
            await self._put_event(
                RealtimeToolStart(
                    info=self._event_info,
                    tool=v8[event.name],
                    agent=self._current_agent,
                )
            )

            v10 = v8[event.name]
            v11 = ToolContext.from_agent_context(self._context_wrapper, event.call_id)
            v12 = await v10.on_invoke_tool(v11, event.arguments)

            await self._model.send_tool_output(event, str(v12), True)

            await self._put_event(
                RealtimeToolEnd(
                    info=self._event_info,
                    tool=v10,
                    output=v12,
                    agent=self._current_agent,
                )
            )
        elif event.name in v9:
            # TODO (rm) Add support for handoffs
            pass
        else:
            # TODO (rm) Add error handling
            pass

    def _get_new_history(
        self,
        old_history: list[RealtimeItem],
        event: RealtimeModelInputAudioTranscriptionCompletedEvent | RealtimeItem,
    ) -> list[RealtimeItem]:
        # Merge transcript into placeholder input_audio message.
        if isinstance(event, RealtimeModelInputAudioTranscriptionCompletedEvent):
            v15: list[RealtimeItem] = []
            for v16 in old_history:
                if v16.item_id == event.item_id and v16.type == "message" and v16.role == "user":
                    v17: list[InputText | InputAudio] = []
                    for v18 in v16.content:
                        if v18.type == "input_audio":
                            v19 = v18.model_copy(update={"transcript": event.transcript})
                            v17.append(v19)
                        else:
                            v17.append(v18)  # type: ignore
                    v15.append(
                        v16.model_copy(update={"content": v17, "status": "completed"})
                    )
                else:
                    v15.append(v16)
            return v15

        # Otherwise it's just a new item
        # TODO (rm) Add support for audio storage config

        # If the item already exists, update it
        v20 = next(
            (i for i, v22 in enumerate(old_history) if v22.item_id == event.item_id), None
        )
        if v20 is not None:
            v15 = old_history.copy()
            v15[v20] = event
            return v15
        # Otherwise, insert it after the previous_item_id if that is set
        elif event.previous_item_id:
            # Insert the new item after the previous item
            v21 = next(
                (i for i, v23 in enumerate(old_history) if v23.item_id == event.previous_item_id),
                None,
            )
            if v21 is not None:
                v15 = old_history.copy()
                v15.insert(v21 + 1, event)
                return v15
        # Otherwise, add it to the end
        return old_history + [event]

)
