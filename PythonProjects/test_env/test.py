import torch

print(f"PyTorch version : {torch.__version__}")
print(f"CUDA available  : {torch.cuda.is_available()}")

if torch.cuda.is_available():
    print(f"GPU             : {torch.cuda.get_device_name(0)}")
else:
    print("No CUDA GPU detected.")

import cv2
import numpy as np

img = np.zeros((600, 600, 3), dtype=np.uint8)

cv2.putText(
    img,
    "OpenCV GUI Works",
    (50, 300),
    cv2.FONT_HERSHEY_SIMPLEX,
    1,
    (0, 255, 0),
    2
)

cv2.imshow("OpenCV GUI Test", img)
cv2.waitKey(0)
cv2.destroyAllWindows()

print("OpenCV GUI test completed successfully.")