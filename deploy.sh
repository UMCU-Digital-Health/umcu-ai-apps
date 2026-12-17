read -p "Which app do you want to deploy? Options: 'LLM_EVAL'/1 ; 'LLM_MON_API'/2 ;" APP

APP=${APP:-N}
if [[ $APP == 'LLM_EVAL' || $APP == "1" ]]; then
    # The LLM evaluation variables keep their original names, so existing .env files still work.
    MANIFEST_VAR=MANIFEST_FILE_LLM_EVAL
    APP_ID_ACC_VAR=APP_ID_acc
    APP_ID_PROD_VAR=APP_ID_prod
    APP_NAME_ACC_VAR=APP_NAME_acc
    APP_NAME_PROD_VAR=APP_NAME_prod
    EXPORT_ARGS=()
elif [[ $APP == 'LLM_MON_API' || $APP == "2" ]]; then
    MANIFEST_VAR=MANIFEST_FILE_LLM_MON_API
    APP_ID_ACC_VAR=APP_ID_LLM_MON_API_acc
    APP_ID_PROD_VAR=APP_ID_LLM_MON_API_prod
    APP_NAME_ACC_VAR=APP_NAME_LLM_MON_API_acc
    APP_NAME_PROD_VAR=APP_NAME_LLM_MON_API_prod
    EXPORT_ARGS=(--extra llm-monitoring)
else
    echo "Invalid option"
    return
fi

for VAR in PERSONAL_API_KEY $MANIFEST_VAR $APP_ID_ACC_VAR $APP_ID_PROD_VAR $APP_NAME_ACC_VAR $APP_NAME_PROD_VAR
do
    if [[ -z ${!VAR+x} ]]; then
        echo "env variable" $VAR "missing"
        return
    fi
done

read -p "What do you want to deploy? Options: 'ACC'/1 ; 'PROD'/2 ;" APPLICATION

APPLICATION=${APPLICATION:-N}
if [[ $APPLICATION == 'ACC' || $APPLICATION == "1" ]]; then
    echo "Deploying acceptation environment"
    cp ${!MANIFEST_VAR} manifest.json
    APP_ID=${!APP_ID_ACC_VAR}
    APP_NAME=${!APP_NAME_ACC_VAR}
elif [[ $APPLICATION == 'PROD' || $APPLICATION == "2" ]]; then
    echo "Deploying production environment"
    cp ${!MANIFEST_VAR} manifest.json
    APP_ID=${!APP_ID_PROD_VAR}
    APP_NAME=${!APP_NAME_PROD_VAR}
else
    echo "Invalid option"
    return
fi

# Export the current Python environment's dependencies to a requirements.txt file
uv export --frozen -q --no-hashes --no-default-groups "${EXPORT_ARGS[@]}" -o requirements.txt

if [[ $APP_ID == '' ]]; then
    echo "New deployment selected. Not using stored APP_ID in .env."
    rsconnect deploy manifest manifest.json \
        --server https://rsc.ds.umcutrecht.nl/ \
        -i \
        --new \
        --api-key "$PERSONAL_API_KEY" \
        --title "$APP_NAME"

    echo "Please update the .env file with the new APP_ID you just created and is shown above."
else
    rsconnect deploy manifest manifest.json \
        --server https://rsc.ds.umcutrecht.nl/ \
        -i \
        --api-key "$PERSONAL_API_KEY" \
        --app-id "$APP_ID" \
        --title "$APP_NAME"
fi

rm manifest.json
rm requirements.txt
