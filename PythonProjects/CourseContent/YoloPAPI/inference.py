from ultralytics import YOLO
import cv2
import os
import numpy as np

# Load the image
image_path = "airport.jpg"  # Replace with your image path
save_path = "detected_image.jpg"  # Specify the save path
yolo_model = "./yolo11m.pt"
detection_thickness = 6
font_scale = 2
font_thickness = 4

cv2.namedWindow('yolo', cv2.WINDOW_KEEPRATIO)

# Generate unique RGB colors for each class
def generate_colors(num_classes):
    colors = []
    for i in range(num_classes):
        # Calculate the hue value
        hue = int((i / num_classes) * 180)  # Scale hue to [0, 180] for OpenCV
        # Create a color in HSV and convert to BGR
        hsv_color = np.array([[[hue, 255, 255]]], dtype=np.uint8)  # Create a 1x1 image in HSV
        bgr_color = cv2.cvtColor(hsv_color, cv2.COLOR_HSV2BGR)[0][0].tolist()  # Convert to BGR
        colors.append(bgr_color)
    return colors

frame = cv2.imread(image_path)
image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)

# Load a pretrained YOLO model (recommended for training)
model = YOLO(yolo_model)
# Perform inference
results = model(image_rgb)
# Get the detections
detections = results[0].boxes  # Access the boxes from the results

# Get unique class IDs
class_ids = detections.cls.unique()  # Get unique class IDs
num_classes = len(class_ids)
color_map = generate_colors(num_classes)
# Create a mapping from class ID to color index
class_to_color_dict= {int(cls): color_map[idx] for idx, cls in enumerate(class_ids)}

for result in results:
    # get the classes names
    classes_names = result.names

    # iterate over each box
    for box in result.boxes:
        # check if confidence is greater than 40 percent
        if box.conf[0] > 0.4:
            # get coordinates
            [x1, y1, x2, y2] = box.xyxy[0]
            # convert to int
            x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)

            # get the class
            cls = int(box.cls[0])

            # get the class name
            class_name = classes_names[cls]

            # get the respective colour
            colour = class_to_color_dict[cls]

            # draw the rectangle
            cv2.rectangle(frame, (x1, y1), (x2, y2), colour, detection_thickness)

            # put the class name and confidence on the image
            cv2.putText(frame, f'{classes_names[int(box.cls[0])]} {box.conf[0]:.2f}', (x1, y1),
                        cv2.FONT_HERSHEY_SIMPLEX, font_scale, colour, font_thickness)

cv2.imshow("yolo",frame)
# cv2.resizeWindow("yolo", 960, 960)

# Wait for key press
while True:
    key = cv2.waitKey(1) & 0xFF  # Wait for a key press
    if key == ord('s'):  # If 's' is pressed
        cv2.imwrite(save_path, frame)  # Save the image
        print(f"Image saved as {save_path}")
    elif key == ord('q'):  # If 'q' is pressed, exit
        break

cv2.destroyAllWindows()
