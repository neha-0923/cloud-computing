# A2 manual setup steps

Every Google Cloud resource A2 needs, in order. A6 will turn these into Terraform.

**Status column:** a step is only "Done" once it has been run and its output checked.
Commands are for a Bash shell such as Google Cloud Shell, run from the project folder.

| Step | Creates | Status |
| --- | --- | --- |
| 1 | Settings for this shell session | Not run |
| 2 | Enabled Google Cloud services | Not run |
| 3 | Two buckets | Not run |
| 4 | Two service accounts | Not run |
| 5 | Permissions for storage and events | Not run |
| 6 | HTTP function | Not run |
| 7 | Upload function | Not run |
| 8 | Permission to call the functions | Not run |
| 9 | Eventarc trigger | Not run |

## 1. Settings

Replace the first value. These last only until the shell closes.

```bash
export PROJECT_ID="your-project-id"
export REGION="europe-west2"
export UPLOAD_BUCKET="${PROJECT_ID}-uploads"
export RESULTS_BUCKET="${PROJECT_ID}-results"
export RUN_SA="text-analysis-run@${PROJECT_ID}.iam.gserviceaccount.com"
export TRIGGER_SA="text-analysis-trigger@${PROJECT_ID}.iam.gserviceaccount.com"
gcloud config set project "$PROJECT_ID"
export PROJECT_NUMBER="$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')"
```

## 2. Enable services

```bash
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com eventarc.googleapis.com \
  pubsub.googleapis.com storage.googleapis.com
```

## 3. Buckets

Both are private. Results are kept apart so that saving one cannot start the upload function.

```bash
gcloud storage buckets create "gs://$UPLOAD_BUCKET" "gs://$RESULTS_BUCKET" \
  --location="$REGION" --uniform-bucket-level-access --public-access-prevention
```

## 4. Service accounts

```bash
gcloud iam service-accounts create text-analysis-run \
  --display-name="Runs the text analysis functions"
```

```bash
gcloud iam service-accounts create text-analysis-trigger \
  --display-name="Delivers upload events"
```

## 5. Permissions

| Who | Role | On | Why |
| --- | --- | --- | --- |
| `text-analysis-run` | Storage Object Viewer | Uploads bucket | Read files and their metadata |
| `text-analysis-run` | Storage Object Creator | Results bucket | Save results, not change or delete them |
| `text-analysis-trigger` | Eventarc Event Receiver | Project | Receive events |
| `text-analysis-trigger` | Cloud Run Invoker | Upload function only (step 8) | Call the function |
| Cloud Storage service agent | Pub/Sub Publisher | Project | Lets Cloud Storage announce uploads |
| Default Compute service account | Cloud Run Builder | Project | Builds the code. Does not run it |

```bash
gcloud storage buckets add-iam-policy-binding "gs://$UPLOAD_BUCKET" \
  --member="serviceAccount:$RUN_SA" --role=roles/storage.objectViewer
```

```bash
gcloud storage buckets add-iam-policy-binding "gs://$RESULTS_BUCKET" \
  --member="serviceAccount:$RUN_SA" --role=roles/storage.objectCreator
```

```bash
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:$TRIGGER_SA" --role=roles/eventarc.eventReceiver --condition=None
```

```bash
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:$(gcloud storage service-agent --project="$PROJECT_ID")" \
  --role=roles/pubsub.publisher --condition=None
```

```bash
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:${PROJECT_NUMBER}-compute@developer.gserviceaccount.com" \
  --role=roles/run.builder --condition=None
```

## 6. HTTP function

```bash
gcloud run deploy analyse-http --source=. --function=analyse_http \
  --base-image=python313 --region="$REGION" --no-allow-unauthenticated \
  --service-account="$RUN_SA" --max-instances=3 \
  --set-env-vars="PROJECT_ID=$PROJECT_ID,UPLOAD_BUCKET=$UPLOAD_BUCKET,RESULTS_BUCKET=$RESULTS_BUCKET"
```

## 7. Upload function

```bash
gcloud run deploy analyse-upload --source=. --function=analyse_upload \
  --base-image=python313 --region="$REGION" --no-allow-unauthenticated \
  --service-account="$RUN_SA" --max-instances=3 \
  --set-env-vars="PROJECT_ID=$PROJECT_ID,UPLOAD_BUCKET=$UPLOAD_BUCKET,RESULTS_BUCKET=$RESULTS_BUCKET"
```

## 8. Permission to call the functions

```bash
gcloud run services add-iam-policy-binding analyse-http --region="$REGION" \
  --member="user:$(gcloud config get-value account)" --role=roles/run.invoker
```

```bash
gcloud run services add-iam-policy-binding analyse-upload --region="$REGION" \
  --member="serviceAccount:$TRIGGER_SA" --role=roles/run.invoker
```

## 9. Eventarc trigger

It can take a few minutes before the first event arrives.

```bash
gcloud eventarc triggers create analyse-upload-trigger --location="$REGION" \
  --destination-run-service=analyse-upload --destination-run-region="$REGION" \
  --event-filters="type=google.cloud.storage.object.v1.finalized" \
  --event-filters="bucket=$UPLOAD_BUCKET" \
  --service-account="$TRIGGER_SA"
```

## To check after deployment

- Calling the HTTP function twice for the same file must succeed both times. The second
  save must be refused as "already exists" (412) and not as "no permission" (403), because
  the function may create results but not overwrite them. Tests with fakes cannot prove this.

## Sources

- [Deploy a Cloud Run function](https://docs.cloud.google.com/run/docs/deploy-functions)
- [Deploy from source code](https://docs.cloud.google.com/run/docs/deploying-source-code)
- [Trigger functions from Cloud Storage](https://docs.cloud.google.com/run/docs/tutorials/trigger-functions-storage)
- [Create triggers from Cloud Storage events](https://docs.cloud.google.com/run/docs/triggering/storage-triggers)
- [Request preconditions](https://docs.cloud.google.com/storage/docs/request-preconditions)
- [Call a private service](https://docs.cloud.google.com/run/docs/authenticating/developers)
