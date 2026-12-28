import SendIcon from "@mui/icons-material/Send";
import Alert from "@mui/material/Alert";
import Box from "@mui/material/Box";
import Button from "@mui/material/Button";
import CircularProgress from "@mui/material/CircularProgress";
import Paper from "@mui/material/Paper";
import Stack from "@mui/material/Stack";
import TextField from "@mui/material/TextField";
import Typography from "@mui/material/Typography";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback, useEffect, useRef, useState } from "react";

import {
  type AssistantQuickReply,
  getAssistantHistory,
  postAssistantChat,
} from "../api/assistant";
import { getErrorMessage } from "../api/errors";
import { PageHeader } from "../components/common/PageHeader";
import { useAssistantSession } from "../hooks/useAssistantSession";

type ChatTurn = {
  role: "user" | "assistant";
  content: string;
  quickReplies?: AssistantQuickReply[];
};

function toTurns(
  messages: {
    role: string;
    content: string;
    quick_replies: AssistantQuickReply[];
  }[],
): ChatTurn[] {
  return messages
    .filter((m) => m.role === "user" || m.role === "assistant")
    .map((m) => ({
      role: m.role as "user" | "assistant",
      content: m.content,
      quickReplies:
        m.role === "assistant" && m.quick_replies?.length
          ? m.quick_replies
          : undefined,
    }));
}

export function AssistantPage() {
  const queryClient = useQueryClient();
  const { sessionId, setSessionId, resolving } = useAssistantSession();
  const [input, setInput] = useState("");
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const bottomRef = useRef<HTMLDivElement | null>(null);
  /** Avoid refetched history overwriting messages already shown in the UI. */
  const hydratedSessionRef = useRef<string | null>(null);

  const historyQuery = useQuery({
    queryKey: ["assistant-history", sessionId],
    queryFn: () => getAssistantHistory(sessionId!),
    enabled: Boolean(sessionId),
    staleTime: 30_000,
  });

  useEffect(() => {
    hydratedSessionRef.current = null;
    if (!sessionId) {
      setTurns([]);
    }
  }, [sessionId]);

  useEffect(() => {
    if (!sessionId) {
      return;
    }
    if (
      historyQuery.isSuccess &&
      historyQuery.data?.messages &&
      hydratedSessionRef.current !== sessionId
    ) {
      setTurns(toTurns(historyQuery.data.messages));
      hydratedSessionRef.current = sessionId;
    }
  }, [sessionId, historyQuery.isSuccess, historyQuery.data]);

  const chatMutation = useMutation({
    mutationFn: postAssistantChat,
    onSuccess: async (data) => {
      setSessionId(data.session_id);
      hydratedSessionRef.current = data.session_id;
      setTurns((prev) => [
        ...prev.map((turn) =>
          turn.role === "assistant"
            ? { ...turn, quickReplies: undefined }
            : turn,
        ),
        {
          role: "assistant",
          content: data.reply,
          quickReplies: data.quick_replies?.length
            ? data.quick_replies
            : undefined,
        },
      ]);
      await queryClient.invalidateQueries({
        queryKey: ["assistant-history", data.session_id],
      });
    },
    onError: (_error, variables) => {
      setInput(variables.message);
      setTurns((prev) => {
        const last = prev.at(-1);
        if (last?.role === "user" && last.content === variables.message) {
          return prev.slice(0, -1);
        }
        return prev;
      });
    },
  });

  const submitUserMessage = useCallback(
    (text: string) => {
      const trimmed = text.trim();
      if (!trimmed || chatMutation.isPending) {
        return;
      }
      setInput("");
      setTurns((prev) => [
        ...prev.map((turn) =>
          turn.role === "assistant"
            ? { ...turn, quickReplies: undefined }
            : turn,
        ),
        { role: "user", content: trimmed },
      ]);
      chatMutation.mutate({ message: trimmed, session_id: sessionId });
    },
    [chatMutation, sessionId],
  );

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns, chatMutation.isPending]);

  const handleSend = () => {
    submitUserMessage(input);
  };

  const handleNewConversation = () => {
    setSessionId(null);
    setTurns([]);
    hydratedSessionRef.current = null;
    queryClient.removeQueries({ queryKey: ["assistant-history"] });
  };

  const historyError =
    historyQuery.isError && sessionId
      ? getErrorMessage(historyQuery.error)
      : null;

  const lastTurnIndex = turns.length - 1;

  return (
    <Stack spacing={2}>
      <PageHeader
        title="Support Assistant"
        subtitle="Ask about policies and FAQs or manage your tickets with natural language."
        actions={
          <Button variant="outlined" size="small" onClick={handleNewConversation}>
            New conversation
          </Button>
        }
      />
      {historyError ? <Alert severity="warning">{historyError}</Alert> : null}
      {chatMutation.isError ? (
        <Alert severity="error">{getErrorMessage(chatMutation.error)}</Alert>
      ) : null}
      <Paper
        variant="outlined"
        sx={{
          minHeight: 360,
          maxHeight: "calc(100vh - 280px)",
          overflow: "auto",
          p: 2,
          bgcolor: "background.paper",
        }}
      >
        {(resolving || historyQuery.isLoading) && sessionId ? (
          <Stack alignItems="center" py={4}>
            <CircularProgress size={28} />
            <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>
              Loading conversation…
            </Typography>
          </Stack>
        ) : null}
        {!historyQuery.isLoading && turns.length === 0 ? (
          <Typography color="text.secondary" variant="body2">
            Try: &quot;What is your ticket resolution or SLA policy?&quot; or
            &quot;What is the status of ticket #123?&quot;
          </Typography>
        ) : null}
        <Stack spacing={2}>
          {turns.map((turn, index) => {
            const showChoices =
              turn.role === "assistant" &&
              index === lastTurnIndex &&
              !chatMutation.isPending &&
              (turn.quickReplies?.length ?? 0) > 0;

            return (
              <Box
                key={`${turn.role}-${index}`}
                sx={{
                  alignSelf: turn.role === "user" ? "flex-end" : "flex-start",
                  maxWidth: "85%",
                }}
              >
                <Paper
                  elevation={0}
                  sx={{
                    p: 1.5,
                    bgcolor: turn.role === "user" ? "primary.main" : "grey.100",
                    color:
                      turn.role === "user"
                        ? "primary.contrastText"
                        : "text.primary",
                  }}
                >
                  <Typography variant="body2" sx={{ whiteSpace: "pre-wrap" }}>
                    {turn.content}
                  </Typography>
                </Paper>
                {showChoices ? (
                  <Stack
                    direction="row"
                    flexWrap="wrap"
                    gap={1}
                    sx={{ mt: 1 }}
                    useFlexGap
                  >
                    {turn.quickReplies?.map((choice) => (
                      <Button
                        key={`${choice.label}-${choice.message}`}
                        size="small"
                        variant="outlined"
                        onClick={() => submitUserMessage(choice.message)}
                        sx={{ textTransform: "none", maxWidth: "100%" }}
                      >
                        {choice.label}
                      </Button>
                    ))}
                  </Stack>
                ) : null}
              </Box>
            );
          })}
          {chatMutation.isPending ? (
            <Typography variant="body2" color="text.secondary">
              Assistant is thinking…
            </Typography>
          ) : null}
          <div ref={bottomRef} />
        </Stack>
      </Paper>
      <Stack
        component="form"
        direction="row"
        spacing={1}
        onSubmit={(event) => {
          event.preventDefault();
          handleSend();
        }}
      >
        <TextField
          fullWidth
          multiline
          maxRows={4}
          placeholder="Type your message… (Enter to send, Shift+Enter for new line)"
          value={input}
          onChange={(event) => setInput(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              handleSend();
            }
          }}
        />
        <Button
          type="submit"
          variant="contained"
          endIcon={<SendIcon />}
          disabled={!input.trim() || chatMutation.isPending}
          sx={{ flexShrink: 0 }}
        >
          Send
        </Button>
      </Stack>
    </Stack>
  );
}