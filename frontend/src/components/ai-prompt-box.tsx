import React, { useEffect, useRef, useState } from "react";
import * as Tooltip from "@radix-ui/react-tooltip";
import { ArrowUp, Folder, Mic, Paperclip, Square } from "lucide-react";
import { cn } from "@/lib/utils";

interface PromptInputBoxProps {
  value: string;
  onChange: React.ChangeEventHandler<HTMLTextAreaElement>;
  onKeyDown: React.KeyboardEventHandler<HTMLTextAreaElement>;
  onAttachFiles: () => void;
  onAttachFolder: () => void;
  onVoiceToggle: () => void;
  textareaRef: React.Ref<HTMLTextAreaElement>;
  placeholder: string;
  label: string;
  language: string;
  direction: "auto" | "rtl";
  maxLength: number;
  canSend: boolean;
  loading: boolean;
  busy: boolean;
  uploading: boolean;
  voiceActive: boolean;
  recording: boolean;
}

function ActionTooltip({ label, children }: { label: string; children: React.ReactElement }) {
  return (
    <Tooltip.Root>
      <Tooltip.Trigger asChild>{children}</Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content className="composer-tooltip" side="top" sideOffset={7}>
          {label}
          <Tooltip.Arrow className="composer-tooltip__arrow" />
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}

export const PromptInputBox = React.forwardRef<HTMLDivElement, PromptInputBoxProps>(
  function PromptInputBox(
    {
      value,
      onChange,
      onKeyDown,
      onAttachFiles,
      onAttachFolder,
      onVoiceToggle,
      textareaRef,
      placeholder,
      label,
      language,
      direction,
      maxLength,
      canSend,
      loading,
      busy,
      uploading,
      voiceActive,
      recording,
    },
    ref,
  ) {
    const [menuOpen, setMenuOpen] = useState(false);
    const menuRef = useRef<HTMLDivElement>(null);
    const triggerRef = useRef<HTMLButtonElement>(null);

    useEffect(() => {
      if (!menuOpen) return;

      function closeOnOutsidePointer(event: PointerEvent) {
        if (event.target instanceof Node && menuRef.current?.contains(event.target)) return;
        setMenuOpen(false);
      }

      function closeOnEscape(event: KeyboardEvent) {
        if (event.key !== "Escape") return;
        setMenuOpen(false);
        triggerRef.current?.focus();
      }

      document.addEventListener("pointerdown", closeOnOutsidePointer);
      document.addEventListener("keydown", closeOnEscape);
      return () => {
        document.removeEventListener("pointerdown", closeOnOutsidePointer);
        document.removeEventListener("keydown", closeOnEscape);
      };
    }, [menuOpen]);

    function chooseAttachment(onChoose: () => void) {
      setMenuOpen(false);
      onChoose();
    }

    return (
      <Tooltip.Provider delayDuration={350}>
        <div
          aria-busy={loading || uploading}
          className={cn("composer-box", recording && "composer-box--recording")}
          ref={ref}
        >
          <label className="sr-only" htmlFor="question">{label}</label>
          <div className="composer-box__editor">
            <textarea
              dir={direction}
              id="question"
              lang={language}
              maxLength={maxLength}
              onChange={onChange}
              onKeyDown={onKeyDown}
              placeholder={placeholder}
              readOnly={voiceActive}
              ref={textareaRef}
              rows={1}
              value={value}
            />
          </div>
          <div className="composer-box__toolbar">
            <div className="composer-box__tools">
              <div className="attachment-picker" ref={menuRef}>
                <ActionTooltip label="Joindre des fichiers ou un dossier">
                  <button
                    aria-controls="attachment-picker-menu"
                    aria-expanded={menuOpen}
                    aria-label="Joindre des fichiers ou un dossier"
                    className="composer-tool attachment-picker__trigger"
                    disabled={loading || busy}
                    onClick={() => setMenuOpen((open) => !open)}
                    ref={triggerRef}
                    type="button"
                  >
                    <Paperclip aria-hidden="true" size={18} />
                  </button>
                </ActionTooltip>
                {menuOpen && (
                  <div
                    aria-label="Type de pièce jointe"
                    className="attachment-picker__menu"
                    id="attachment-picker-menu"
                    role="group"
                  >
                    <button type="button" onClick={() => chooseAttachment(onAttachFiles)}>
                      <Paperclip aria-hidden="true" size={17} />
                      Fichiers
                    </button>
                    <button type="button" onClick={() => chooseAttachment(onAttachFolder)}>
                      <Folder aria-hidden="true" size={17} />
                      Dossier
                    </button>
                  </div>
                )}
              </div>
              {uploading && <span className="composer-progress">Importation…</span>}
            </div>
            <div className="composer-box__actions">
              <ActionTooltip
                label={
                  recording
                    ? "Arrêter l’enregistrement"
                    : canSend
                      ? "Envoyer la question"
                      : "Enregistrer une question"
                }
              >
                <button
                  aria-label={recording ? "Arrêter l’enregistrement" : "Enregistrer une question vocalement"}
                  aria-pressed={recording}
                  className="composer-tool composer-tool--voice"
                  disabled={loading || uploading || (voiceActive && !recording)}
                  onClick={onVoiceToggle}
                  type="button"
                >
                  {recording
                    ? <Square aria-hidden="true" fill="currentColor" size={16} />
                    : <Mic aria-hidden="true" className="text-[#9CA3AF]" size={18} />}
                </button>
              </ActionTooltip>
              <ActionTooltip label={loading ? "Recherche en cours…" : "Envoyer la question"}>
                <button
                  aria-label="Envoyer la question"
                  className="send-btn"
                  disabled={!canSend}
                  type="submit"
                >
                  {loading
                    ? <Square aria-hidden="true" fill="currentColor" size={14} />
                    : <ArrowUp aria-hidden="true" size={16} />}
                </button>
              </ActionTooltip>
            </div>
          </div>
        </div>
      </Tooltip.Provider>
    );
  },
);

PromptInputBox.displayName = "PromptInputBox";
