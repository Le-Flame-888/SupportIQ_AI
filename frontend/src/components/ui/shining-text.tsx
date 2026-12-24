"use client";

import { motion, useReducedMotion } from "framer-motion";

type ShiningTextProps = {
  text: string;
};

export function ShiningText({ text }: ShiningTextProps) {
  const prefersReducedMotion = useReducedMotion();

  return (
    <motion.span
      className="shining-text"
      initial={{ backgroundPosition: "200% 0" }}
      animate={{ backgroundPosition: "-200% 0" }}
      transition={{
        repeat: Infinity,
        repeatType: "loop",
        repeatDelay: 0,
        duration: prefersReducedMotion ? 3.5 : 2,
        ease: "linear",
      }}
    >
      {text}
    </motion.span>
  );
}
