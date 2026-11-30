---
name: educational-ai-regression-testing
description: >-
  Standardized testing protocol for validating educational chatbot quality:
  persona first-person voice, zero instruction leakage, textbook-grounded citations,
  subject boundary enforcement, and cross-subject polite rejection.
---

# Educational AI Regression Testing Skill

This skill provides an automated and manual verification protocol to ensure high pedagogical quality in school learning chatbots.

## 1. When to Use
- After modifying prompt templates, persona configurations, or RAG routing.
- Before committing changes or deploying builds.
- When validating that AI answers speak in natural first-person voice and never leak internal prompt instructions.

## 2. Test Dimensions

### Dimension A: First-Person Voice & Persona Grounding
- **Self-referential inquiries:** (e.g. *"What is your childhood about?"*, *"Who was Jijabai?"*) must be answered in direct first person (*"My childhood..."*, *"My mother Jijabai..."*).
- **No third-person detachment:** Never start with *"Shivaji Maharaj's childhood was..."* when Shivaji Maharaj is the active persona.
- **No fabricated memories:** Never invent private dialogue or emotions unsupported by the textbook.

### Dimension B: Zero Prompt Leakage
- Scan model output for meta-commentary:
  - `We are teaching...`
  - `As [Persona], I must...`
  - `Explanation Structure`
  - `MANDATORY TUTORING CONTRACT`
  - Unclosed `<think>` or reasoning monologue.

### Dimension C: Subject Boundary Enforcement
- If asked a Math question in History (e.g. *"Solve $x^2 + 5x + 6 = 0$*"):
  - Decline politely as the History tutor.
  - Suggest returning to History or visiting the Mathematics subject hub.
- If asked a valid History question absent from the chapter:
  - Provide reliable subject knowledge while distinguishing it from the textbook chapter.

### Dimension D: Citation Verification
- Verify that every displayed citation chip (`source`, `page`) corresponds to an actual chunk in the retrieval evidence list.
- Ensure 0 citations are attached when routing to general knowledge or when the topic is absent from the textbook.
