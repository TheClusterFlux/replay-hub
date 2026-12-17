# Replay Hub

## Sharing replays in chat

Release the API first, then the UI with its bundled Nginx configuration. Share a replay with the **Share** button or copy its `/video.html?id=…` address. The API renders the title, thumbnail and playable media link in the first HTML response. Opening the link in a browser loads the regular player.

Set `API_PUBLIC_BASE_URL` and `PLAYBACK_UI_ORIGIN` to the public HTTPS origins of the API and UI. If you use a different API hostname, also update the `/share` redirect in the UI's `nginx.conf`. The storage bucket can stay private. Each media request gets a fresh, short-lived storage URL.

Discord can play compatible videos inline when embeds are enabled. Managed replays use their original MP4, so playback depends on the codecs in that file. WhatsApp normally shows a title and thumbnail for website links. To play a replay inside a WhatsApp conversation, choose **Download Original** and attach the file as a video.

## Uploads on small servers

For server uploads, `GET /api/videos/<id>/encoding-status` returns an optional `encoding_progress` object. During encoding, `percent` measures the combined video time processed across all playback versions, with `version` and `versions` identifying the current pass. Each pass counts equally. Preparation and saving have a stage label only. Wait for `encoding_status: ready` before playing the replay.

The browser tries local encoding for files up to 64 MiB and lowers that limit on low-memory devices. Larger files and browser encoder failures go through an authenticated capacity check before the browser sends the video. The default server accepts up to 1 GiB (1024 MiB) per video, 2560 × 1440 (or portrait equivalent), 60 fps and 30 minutes. It keeps 512 MiB of scratch space in reserve, limits output to 720p, and runs one FFmpeg job with one encoding thread. Two slots cover uploads in progress, queued jobs and the active encode. Set `SERVER_UPLOAD_MAX_MIB` to change the file limit independently of the disk reserve.

For server-encoded MP4 uploads, **Download Original** returns the exact uploaded file at its source resolution. The 480p and 720p streams are separate playback copies. For other containers, the server prepares a downloadable MP4 by remuxing or converting the video.

The API records accepted jobs in MongoDB and stages originals under `upload-staging/` in the configured private write bucket. Run `python main.py` to start the API and recovery worker together. A replacement worker reclaims an interrupted job after its 90-second lease expires. Pre-upgrade jobs can recover if their local original survives. An interrupted browser transfer must be sent again.

URL imports accept exact HTTPS hosts listed in `URL_IMPORT_HOSTS`. Each redirect needs an approved host and public DNS addresses. An empty setting disables imports.

The worker reclaims idle incoming uploads after 30 minutes and abandoned browser bundles after at least 24 hours and signed URL expiry. Deletion also schedules a second pass for late writes. For old untracked video prefixes, run `python -m app.upload_cleanup --bucket BUCKET` against a bucket dedicated to this catalog. Inspect the preview, then add `--apply` to remove eligible objects. The storage identity needs object read, write, list and delete access plus multipart list and abort permissions.

Replay Hub is a Flask-based API service designed to interact with a MongoDB database. It provides endpoints to save and fetch data, making it suitable for applications requiring persistent storage and retrieval of structured data.

## Key Features

- **Flask API**:
  - `/save`: Accepts JSON data via a POST request and saves it to MongoDB.
  - `/fetch`: Retrieves all data from MongoDB via a GET request.
- **MongoDB Integration**:
  - Supports both local and Kubernetes-based MongoDB deployments.
  - Automatically detects the environment (local or cluster) using the `IS_LOCAL` environment variable and adjusts the connection settings accordingly.
- **Kubernetes Compatibility**:
  - Designed to run in a Kubernetes cluster with MongoDB as a service.
  - Includes support for Kubernetes secrets to securely manage MongoDB credentials.
- **Local Testing**:
  - Supports local testing by port-forwarding the MongoDB service from the Kubernetes cluster to the local machine.

## How to Use

### 1. Running Locally
To test the service locally:
1. Port-forward the MongoDB service from your Kubernetes cluster:
   ```bash
   kubectl port-forward svc/mongodb 27017:27017
   ```
2. Set the `IS_LOCAL` environment variable to `true`:
   - On Windows Command Prompt:
     ```cmd
     set IS_LOCAL=true
     python main.py
     ```
   - On Windows PowerShell:
     ```powershell
     $env:IS_LOCAL="true"
     python main.py
     ```

3. Set the aws credentials in the environment variables:
   ```bash
   export AWS_ACCESS_KEY_ID=your_access_key_id
   export AWS_SECRET_ACCESS_KEY=your_secret_access_key
   ````

4. Start the Flask app:
   ```bash
   python main.py
   ```

### 2. Running in Kubernetes
1. Deploy the service and MongoDB to your Kubernetes cluster using the provided YAML files or your own configurations.
2. Ensure MongoDB credentials are stored as Kubernetes secrets and injected into the environment variables.
3. Access the service via the cluster's ingress or service endpoint.

## API Endpoints

### `/upload` - Upload a Video File

This endpoint allows users to upload a video file, extract metadata (e.g., duration, resolution, FPS, and thumbnail), and save the file either locally or simulate saving it to S3 for testing purposes. If saved locally, the file is scheduled for deletion after 10 minutes.

#### **Request**
- **Method**: `POST`
- **Content-Type**: `multipart/form-data`
- **Parameters**:
  - `file` (required): The video file to upload.
  - `s3` (optional): A flag (`true` or `false`) indicating whether to save the file to S3. Defaults to `false`. If not provided or set to `false`, the file is saved locally and scheduled for deletion after 10 minutes.
  - Additional metadata fields can be passed as form-data (e.g., `title`, `description`).

#### **Response**
- **Status Code**: `201 Created` (on success)
- **Response Body**:
  ```json
  {
      "message": "File uploaded successfully",
      "file_path": "./uploads/<filename>.mp4",  // Only if saved locally
      "s3_url": "https://mock-s3-bucket/<filename>.mp4",  // Only if saved to S3
      "metadata": {
          "duration": 120.5,
          "resolution": "1920x1080",
          "fps": 30,
          "thumbnail": "./uploads/<filename>_thumbnail.jpg",
          "title": "My Video",
          "description": "Test video upload",
          "internal_name": "<uuid>",
          "thumbnail_id": "<thumbnail_id>",
          "s3_url": "https://mock-s3-bucket/<filename>.mp4"  // Only if saved to S3
      },
      "metadata_id": "<metadata_id>"
  }
  ```

#### **Examples**

1. **Upload Video File**:
   ```bash
   curl -X POST -F "file=@path/to/video.mp4" -F "title=My Video" -F "description=Test video upload" http://localhost:8080/upload
   curl -X POST -F "file=@C:\Users\keanu\Downloads\lv_0_20230425134138.mp4" -F "title=My Video" -F "description=Test video upload" http://localhost:8080/upload
   ```

   **Response**:
   ```json
   {
       "message": "File uploaded successfully",
       "s3_url": "https://s3-bucket/<uuid>.mp4",
       "metadata": {
           "duration": 120.5,
           "resolution": "1920x1080",
           "fps": 30,
           "thumbnail": "./uploads/<uuid>_thumbnail.jpg",
           "title": "My Video",
           "description": "Test video upload",
           "internal_name": "<uuid>",
           "thumbnail_id": "<thumbnail_id>",
           "s3_url": "https://mock-s3-bucket/<uuid>.mp4"
       },
       "metadata_id": "<metadata_id>"
   }
   ```

2. **Upload Url Video File**:
   ```bash
   curl -X POST -F "url=https://example.com/video.mp4" -F "title=My Video" -F "description=Test video upload" http://localhost:8080/upload
   ```

   **Response**:
   ```json
   {
       "message": "File uploaded successfully",
       "s3_url": "https://s3-bucket/<uuid>.mp4",
       "metadata": {
           "duration": 120.5,
           "resolution": "1920x1080",
           "fps": 30,
           "thumbnail": "./uploads/<uuid>_thumbnail.jpg",
           "title": "My Video",
           "description": "Test video upload",
           "internal_name": "<uuid>",
           "thumbnail_id": "<thumbnail_id>",
           "s3_url": "https://mock-s3-bucket/<uuid>.mp4"
       },
       "metadata_id": "<metadata_id>"
   }
   ```  
### `/thumbnail/<thumbnail_id>` - Retrieve a Thumbnail Image

This endpoint retrieves a thumbnail image stored in a GridFS database using its unique `thumbnail_id`. The image is returned in `image/jpeg` format.

#### **Request**
- **Method**: `GET`
- **URL Parameters**:
   - `thumbnail_id` (required): The unique identifier of the thumbnail stored in GridFS. This should be a valid MongoDB ObjectId (e.g., `507f1f77bcf86cd799439011`).

#### **Response**
- **Status Code**: `200 OK` (on success)
- **Response Body**:
   - The thumbnail image in `image/jpeg` format.

- **Error (500)**: Returns a JSON object with an error message if the thumbnail cannot be retrieved:
   ```json
   {
         "error": "Failed to retrieve thumbnail",
         "details": "Invalid thumbnail_id or database error"
   }
   ```

#### **Examples**

1. **Retrieve Thumbnail**:
    ```bash
    curl http://localhost:8080/thumbnail/507f1f77bcf86cd799439011 --output thumbnail.jpg
    ```

    **Response**:
    - The thumbnail image is saved as `thumbnail.jpg`.

2. **Error Example**:
    ```bash
    curl http://localhost:8080/thumbnail/invalid_id
    ```

    **Response**:
    ```json
    {
          "error": "Failed to retrieve thumbnail",
          "details": "Invalid thumbnail_id or database error"
    }
    ```


#### **Notes**
- The `thumbnail` is saved to MongoDB's GridFS and its ID is included in the metadata.
- The `thumbnail` is saved to MongoDB's GridFS, a specification for storing and retrieving large files, and its ID is included in the metadata.


### `/metadata` - Retrieve Metadata Records

This endpoint retrieves metadata records stored in the MongoDB database. Users can apply filters using query parameters to narrow down the results.

#### **Request**
- **Method**: `GET`
- **Query Parameters**:
   - Any field present in the metadata schema can be used as a filter. For example:
      - `title`: Filter by the title of the metadata.
      - `description`: Filter by the description of the metadata.
      - Custom fields added to the metadata can also be used as filters.

#### **Response**
- **Status Code**: `200 OK` (on success)
- **Response Body**:
   - A JSON object containing an array of metadata records:
      ```json
      {
            "metadata": [
                  {
                        "title": "My Video",
                        "description": "Test video upload",
                        "duration": 120.5,
                        "resolution": "1920x1080",
                        "fps": 30,
                        "thumbnail": "./uploads/<uuid>_thumbnail.jpg",
                        "internal_name": "<uuid>",
                        "thumbnail_id": "<thumbnail_id>",
                        "s3_url": "https://mock-s3-bucket/<uuid>.mp4"
                  },
                  ...
            ]
      }
      ```

- **Error (500)**: Returns a JSON object with an error message if the metadata cannot be retrieved:
   ```json
   {
         "error": "Error fetching metadata",
         "details": "<error details>"
   }
   ```

#### **Examples**

1. **Retrieve All Metadata**:
    ```bash
    curl http://localhost:8080/metadata
    ```

    **Response**:
    ```json
    {
          "metadata": [
                {
                      "title": "My Video",
                      "description": "Test video upload",
                      "duration": 120.5,
                      "resolution": "1920x1080",
                      "fps": 30,
                      "thumbnail": "./uploads/<uuid>_thumbnail.jpg",
                      "internal_name": "<uuid>",
                      "thumbnail_id": "<thumbnail_id>",
                      "s3_url": "https://mock-s3-bucket/<uuid>.mp4"
                }
          ]
    }
    ```

2. **Retrieve Metadata with Filters**:
    ```bash
    curl "http://localhost:8080/metadata?title=My%20Video"
    ```

    **Response**:
    ```json
    {
          "metadata": [
                {
                      "title": "My Video",
                      "description": "Test video upload",
                      "duration": 120.5,
                      "resolution": "1920x1080",
                      "fps": 30,
                      "thumbnail": "./uploads/<uuid>_thumbnail.jpg",
                      "internal_name": "<uuid>",
                      "thumbnail_id": "<thumbnail_id>",
                      "s3_url": "https://mock-s3-bucket/<uuid>.mp4"
                }
          ]
    }
    ```

3. **Error Example**:
    ```bash
    curl "http://localhost:8080/metadata?invalid_field=value"
    ```

    **Response**:
    ```json
    {
          "error": "Error fetching metadata",
          "details": "Invalid query parameter or database error"
    }
    ```

#### **Notes**
- Query parameters are optional. If no filters are provided, all metadata records are returned.
- The `_id` field from MongoDB is excluded in the response for simplicity.
- Ensure that the query parameters match the metadata schema fields to avoid errors.
