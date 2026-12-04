LABEL STUDIO - offline image annotation for the AI & Machine Vision course
==========================================================================
Runs 100% offline on your own PC: your pictures and labels never leave this
machine (COLLECT_ANALYTICS=false, no cloud calls).
Step-by-step version with screenshots: chapter 4 of
  ../MANUAL_Windows11.md   (Windows + WSL2 / Docker Desktop)
  ../MANUAL_Linux.md       (native Linux)


WHAT IS IN THIS FOLDER
----------------------
  compose.yaml                Label Studio service (+ 4 optional ML backends, commented out)
  start-label-studio.ps1      start, wait until ready, fetch API token, open browser
  stop-label-studio.ps1       docker compose down
  export-yolo-dataset.ps1     export a project as a train/val YOLO dataset + data.yaml
  .env                        written for you: LABEL_STUDIO_API_KEY=...  (git-ignored)
  README.txt                  this file


1. START (Windows)
------------------
Make sure Docker Desktop is running, then:
    cd .\Label_Studio
    .\start-label-studio.ps1
(If scripts are blocked, run once: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned)

The script creates the image folder, runs "docker compose up -d", waits until the web
UI answers (up to ~2 minutes on a first start), logs in as the admin account, enables
legacy API tokens, saves the token to .env, and opens your browser.

    Address    http://localhost:9089     <- 9089 on your PC; port 8080 exists only
                                            INSIDE the container (used by ML backends
                                            on the shared ai-network)
    Login      admin@local.test
    Password   admin1234

Those three values come from compose.yaml; start-label-studio.ps1 repeats them on its
$AdminUser / $AdminPass lines - if you change one, change the other. .env holds your
personal API token and is git-ignored: never commit it.


1b. START (Linux - the .ps1 helpers do not run here)
----------------------------------------------------
    cd Label_Studio
    mkdir -p ../PythonProjects/datasets/label-studio/data/files
    docker compose up -d
    until curl -sf http://localhost:9089/user/login/ >/dev/null; do sleep 2; done

Then get the token by hand: avatar (top right) -> Account & Settings -> Access Token
-> copy (if no token is shown: Organization -> API Tokens Settings -> enable Legacy
tokens), and save it:
    echo "LABEL_STUDIO_API_KEY=PASTE_TOKEN_HERE" > .env


2. LABEL YOUR IMAGES
--------------------
a) Copy your pictures into
       ..\PythonProjects\datasets\label-studio\data\files
   (start-label-studio.ps1 creates it). It is inside PythonProjects, so the AI
   container sees exactly the same files at
   /workspace/PythonProjects/datasets/label-studio/data/files

b) Import area -> URL / Local storage -> Upload Files.

c) In the browser: Create Project -> pick a template. For YOLO use
   "Object Detection with bounding boxes". One project per dataset keeps exports clean. Change the Labels accordingly.

d) Draw your boxes. Check the keyboard shortcuts for faster Labelling. Label Studio writes YOLO format at export time. Do keep the class
   (label) names fixed and meaningful while drawing - those names are exactly what
   ends up in classes.txt and in the names: list of the exported data.yaml.


3. EXPORT AS A YOLO TRAINING DATASET
------------------------------------
Open .env, copy the token, then:

    .\export-yolo-dataset.ps1 -ProjectId 1 -ApiToken "PASTE_TOKEN_HERE" `
        -ContainerMountPath /workspace/PythonProjects/datasets/label-studio/data/datasets

-ProjectId is the number in the project URL (your first project = 1, mandatory).
Optional: -DatasetName "myset" (default "dataset"), -TrainSplit 0.8 (80/20 split),
-LabelStudioUrl (only if you changed the published port).

IMPORTANT: -ContainerMountPath defaults to /workspace/datasets, which does NOT exist
in the AI container. Pass the value above once per dataset, otherwise YOLO reports
"Dataset not found" when you train.

Result, in ..\PythonProjects\datasets\label-studio\data\datasets\<DatasetName>\ :

    data.yaml              <- ready for Ultralytics YOLO
    images\train\  images\val\
    labels\train\  labels\val\

No copying needed before training - the export already lives inside PythonProjects.
In the container terminal (.\run_container.ps1 -t):

    cd /workspace/PythonProjects
    yolo detect train data=datasets/label-studio/data/datasets/<DatasetName>/data.yaml model=yolov8n.pt epochs=3 imgsz=320

Alternative: Project -> Export -> "YOLO with Images" downloads a zip through the
browser - fine for a one-off check, but you then unzip, split train/val and write
data.yaml yourself. The script calls the same API and does all of it, repeatably.

Check that folder before you train: a stray classes.txt beside the images, or
annotations in another format (e.g. Pascal-VOC .xml files from the former labelImg
workflow), is a frequent cause of a dataset that cannot be trained.


4. STOP
-------
    .\stop-label-studio.ps1        (just "docker compose down")

Everything persists in ..\PythonProjects\datasets\label-studio\data - an ordinary
folder on your PC, not a container volume - so images, projects, labels and exports
survive restarts and image rebuilds.


5. OPTIONAL: ML BACKENDS (auto-annotation)
------------------------------------------
compose.yaml carries four commented-out backends: segment-anything (host port 9091),
grounding-dino (9092), easyocr (9093), tesseract (9094). Uncomment a service block and
run "docker compose up -d" again. They read LABEL_STUDIO_API_KEY from .env, so start
Label Studio first (or re-run compose once .env has the token). Then add the backend in
the UI: project -> Settings -> Model -> Add ML backend -> http://ml-backend-<name>:9090.
Note: the grounding-dino block builds from a local copy in .\ml-backends\grounding_dino,
which is not in this workspace - recreate it, or point that block at the GitHub context
like the other three. This is optional; labelling works without any ML backend.


6. TROUBLESHOOTING
------------------
401 Unauthorized on export        Legacy API token not enabled: Account & Settings -> Access
                                  Token, plus Organization -> API Tokens Settings -> enable
                                  legacy tokens; put that token in .env.
Connection refused / timeout      Label Studio is not running (.\start-label-studio.ps1), or
                                  the published port in compose.yaml is no longer 9089.
Images do not appear              Files must be in
                                  ..\PythonProjects\datasets\label-studio\data\files;
                                  Local storage path must be /label-studio/data/files,
                                  then click Sync.
"Network ai-network not found"    docker network create ai-network, then start again
                                  (ai-network is shared with the llama.cpp container).
Change to compose.yaml ignored    docker compose up -d --force-recreate
Still stuck? Send your teacher: docker ps -a, docker logs label-studio, and the output
of ..\verify_docker_settings.ps1.
