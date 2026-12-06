#!/bin/sh
# ollama-init (one-shot): pull every model in OLLAMA_PULL_MODELS, then build each Modelfile alias in this folder
# whose base model was pulled (core-ai-service stage 02, D19). Aliases whose base is absent (CPU profile) are
# skipped, not failed. Mounted read-only at /modelfiles; OLLAMA_HOST points the CLI at the ollama service.
set -eu

for m in $OLLAMA_PULL_MODELS; do
  echo "pulling $m"
  ollama pull "$m"
done

for f in /modelfiles/*.Modelfile; do
  [ -e "$f" ] || continue
  name=$(basename "$f" .Modelfile)
  base=$(awk '/^FROM /{print $2}' "$f")
  case " $OLLAMA_PULL_MODELS " in
    *" $base "*)
      echo "creating $name from $base"
      ollama create "$name" -f "$f"
      ;;
    *)
      echo "skipping $name: base $base not in OLLAMA_PULL_MODELS"
      ;;
  esac
done

ollama list
