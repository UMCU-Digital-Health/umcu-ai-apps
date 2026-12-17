read -p "Which manifest do you want to write? Options: 'LLM_EVAL'/1 ; 'LLM_MON_API'/2 ;" APP

APP=${APP:-N}
if [[ $APP == 'LLM_EVAL' || $APP == "1" ]]; then
    APP_MODE="dash"
    ENTRYPOINT="src.umcu_ai_apps.llm_evaluation.app:app"
    MANIFEST_FILE="manifest_llm_eval.json"
    EXPORT_ARGS=""
elif [[ $APP == 'LLM_MON_API' || $APP == "2" ]]; then
    APP_MODE="fastapi"
    # requirements.txt installs the package itself (-e .), so it imports without the src prefix.
    ENTRYPOINT="umcu_ai_apps.llm_monitoring.pipeline.api:app"
    MANIFEST_FILE="manifest_llm_monitoring_api.json"
    EXPORT_ARGS="--extra llm-monitoring"
else
    echo "Invalid option"
    return
fi

# Base command
COMMAND="rsconnect write-manifest $APP_MODE \
--entrypoint $ENTRYPOINT --overwrite \
--exclude logs --exclude notebooks --exclude output --exclude tests --exclude build \
--exclude .dvc --exclude .github --exclude .ruff_cache --exclude .coverage \
--exclude .pytest_cache --exclude .env --exclude .venv --exclude .vscode \
--exclude docs --exclude mlruns --exclude \"manifest_*.json\" --exclude \"**/*.db\" \
--exclude \"**/*.pyc\" --exclude \"**/*.egg-info/*\""

# Generate requirements file
uv export --frozen -q --no-hashes --no-dev $EXPORT_ARGS -o requirements.txt

# Execute the command
eval $COMMAND .
mv manifest.json $MANIFEST_FILE
rm requirements.txt
