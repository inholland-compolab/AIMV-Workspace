import keras
import cv2
import numpy as np

from configs import *

CAM_IDX = 2
THRESHOLD_DEFAULT = 150
FRAME_COUNT_RESET = 5

def predict(model, img):
    imgs = np.array([img])
    res = model.predict(imgs)
    index = np.argmax(res)
    return str(index)

# OpenCV functions

# Threshold slider handler
threshold = THRESHOLD_DEFAULT
def on_threshold(x):
    global threshold
    threshold = x

# Main function to start OpenCV
def start_cv(model):
    cap = cv2.VideoCapture(CAM_IDX)
    cv2.namedWindow('background')
    cv2.namedWindow('filtered')
    cv2.createTrackbar('threshold', 'background', THRESHOLD_DEFAULT, 255, on_threshold)
    frameCount = 0

    while True:
        ret, frame = cap.read()

        frameCount += 1

        # Convert to grayscale
        grayFrame = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # Apply theshold
        _, thr = cv2.threshold(grayFrame, threshold, 255, cv2.THRESH_BINARY_INV)

        # Get central image
        resizedFrame = thr[240-75:240+75, 320-75:320+75]

        # Resize for inference
        iconImg = cv2.resize(resizedFrame, (28, 28)).astype("float32") / 255

        # Pass to model predictor (custom function on top)
        res = predict(model, iconImg)

        # Clear background periodically
        if frameCount == FRAME_COUNT_RESET:
            frameCount = 0

        # Display result
        cv2.putText(frame, res, (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 2, (0, 225, 255), 3)
        cv2.rectangle(frame, (320-80, 240-80), (320+80, 240+80), (255, 255, 255), thickness=8)

        cv2.imshow('filtered', resizedFrame)
        cv2.imshow('background', frame)

        if cv2.waitKey(1) & 0xff == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()

# Main function
def main():
    model = keras.models.load_model(model_save_directory + model_save_file)
    start_cv(model)


# Call main
if __name__ == '__main__':
    main()