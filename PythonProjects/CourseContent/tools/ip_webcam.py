import cv2
import threading

class LiveStream:
    def __init__(self, url):
        self.cap = cv2.VideoCapture(url)
        self.frame = None
        self.ret = None
        self.stopped = False

        # Start background thread
        threading.Thread(target=self.update, daemon=True).start()

    def update(self):
        while not self.stopped:
            ret, frame = self.cap.read()
            if ret:
                self.ret = ret
                self.frame = frame

    def read(self):
        return self.ret, self.frame

    def release(self):
        self.stopped = True
        self.cap.release()


if __name__ == '__main__':
    # Replace with your IP Webcam URL
    url = 'http://192.168.2.12:8080/video'
    stream = LiveStream(url)

    while True:
        ret, frame = stream.read()
        if frame is not None:
            cv2.imshow("Low-Latency IP Webcam", frame)

        if cv2.waitKey(1) == ord('q'):
            break

    stream.release()
    cv2.destroyAllWindows()
