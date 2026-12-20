"use client";
import { useEffect, useRef, useState } from "react";
import gsap from "gsap";
import { motion, AnimatePresence } from "framer-motion";

interface Greeting {
  text: string;
  language: string;
}

interface DynamicTextProps {
  onComplete?: () => void;
  greetingList?: Greeting[];
  intervalMs?: number;
}

const defaultGreetings: Greeting[] = [
  { text: "Hello", language: "English" },
  { text: "Bonjour", language: "French" },
  { text: "안녕하세요", language: "Korean" },
  { text: "Hola", language: "Spanish" },
  { text: "Ciao", language: "Italian" },
  { text: "Hallo", language: "German" },
  { text: "नमस्ते", language: "Hindi" },
  { text: "こんにちは", language: "Japanese" },
];

function DynamicText({
  onComplete,
  greetingList,
  intervalMs = 300,
}: DynamicTextProps) {
  const greetings =
    greetingList && greetingList.length > 0 ? greetingList : defaultGreetings;

  const [currentIndex, setCurrentIndex] = useState(0);
  const [isAnimating, setIsAnimating] = useState(true);
  const onCompleteRef = useRef(onComplete);
  onCompleteRef.current = onComplete;

  useEffect(() => {
    if (!isAnimating) return;

    const interval = setInterval(() => {
      setCurrentIndex((prevIndex) => {
        const nextIndex = prevIndex + 1;
        if (nextIndex >= greetings.length) {
          clearInterval(interval);
          setIsAnimating(false);
          if (onCompleteRef.current) onCompleteRef.current();
          return prevIndex;
        }
        return nextIndex;
      });
    }, intervalMs);

    return () => clearInterval(interval);
  }, [isAnimating, greetings, intervalMs]);

  const textVariants = {
    hidden: { y: 16, opacity: 0 },
    visible: { y: 0, opacity: 1 },
    exit: { y: -36, opacity: 0 },
  };

  return (
    <section
      className="flex min-h-50 items-center justify-center gap-1 p-4"
      aria-label="Rapid greetings in different languages"
    >
      <div className="relative h-16 w-60 flex items-center justify-center overflow-visible">
        {isAnimating ? (
          <AnimatePresence mode="popLayout">
            <motion.div
              key={currentIndex}
              className="absolute flex items-center gap-2 text-2xl xl:text-3xl font-medium text-foreground"
              aria-live="off"
              initial={textVariants.hidden}
              animate={textVariants.visible}
              exit={textVariants.exit}
              transition={{ duration: 0.36, ease: [0.22, 1, 0.36, 1] }}
            >
              <div
                className="h-2 w-2 rounded-full bg-foreground"
                aria-hidden="true"
              />
              {greetings[currentIndex].text}
            </motion.div>
          </AnimatePresence>
        ) : (
          <div className="flex items-center gap-2 text-2xl font-medium text-foreground">
            <div
              className="h-2 w-2 rounded-full bg-foreground"
              aria-hidden="true"
            />
            {greetings[currentIndex].text}
          </div>
        )}
      </div>
    </section>
  );
}

export default function GreetingPreloader({
  greetings,
  intervalMs = 300,
  fullPage = true,
}: {
  greetings?: Greeting[];
  intervalMs?: number;
  fullPage?: boolean;
}) {
  const overlayRef = useRef<HTMLDivElement | null>(null);
  const [done, setDone] = useState(false);

  useEffect(() => {
    const overlay = overlayRef.current;
    if (!overlay) return;

    gsap.set(overlay, { y: 0 });

    if (!fullPage) return;

    overlay.style.zIndex = "11000";
    gsap.set(overlay, { zIndex: 11000 });
    if (document.querySelector("#navbar")) {
      gsap.set("#navbar", { autoAlpha: 0, y: -30 });
    }
    if (document.querySelector("#main-content h1, #main-content h2")) {
      gsap.set("#main-content h1, #main-content h2", { autoAlpha: 0, y: 30 });
    }
    if (document.querySelector("#projectHeader")) {
      gsap.set("#projectHeader", { autoAlpha: 0, y: 20 });
    }
    if (document.querySelector("#hr")) {
      gsap.set("#hr", {
        autoAlpha: 0,
        scaleX: 0,
        width: "100%",
        transformOrigin: "center center",
      });
    }
  }, [fullPage]);

  const handleComplete = () => {
    const overlay = overlayRef.current;
    if (!overlay) return;

    const tl = gsap.timeline({
      delay: 0.35,
      defaults: { ease: "power3.out", duration: 0.9 },
      onComplete: () => setDone(true),
    });

    tl.to(overlay, { yPercent: -110, duration: 1.25, ease: "power3.inOut" });

    if (!fullPage) return;

    if (document.querySelector("#navbar")) {
      tl.to("#navbar", { y: 0, autoAlpha: 1, duration: 0.75 }, "-=0.65");
    }
    if (document.querySelector("#main-content h1, #main-content h2")) {
      tl.to(
        "#main-content h1, #main-content h2",
        { y: 0, autoAlpha: 1, stagger: 0.14, duration: 0.9 },
        "-=0.5",
      );
    }
    if (document.querySelector("#projectHeader")) {
      tl.to("#projectHeader", { y: 0, autoAlpha: 1, duration: 0.6 }, "-=0.4");
    }
    if (document.querySelector("#hr")) {
      tl.to(
        "#hr",
        {
          scaleX: 1,
          autoAlpha: 1,
          duration: 0.8,
          transformOrigin: "center center",
        },
        "-=0.4",
      );
    }
  };

  if (done) return null;

  return (
    <div
      ref={overlayRef}
      className={
        fullPage
          ? "fixed inset-0 z-9999 flex items-center justify-center bg-background"
          : "absolute inset-0 z-20 flex items-center justify-center bg-background"
      }
    >
      <div className="text-center">
        <DynamicText
          onComplete={handleComplete}
          greetingList={greetings}
          intervalMs={intervalMs}
        />
      </div>
    </div>
  );
}
