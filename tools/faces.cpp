// Optional Linux helper for systems with OpenCV installed without Python bindings.
#include <opencv2/objdetect.hpp>
#if CV_VERSION_MAJOR >= 5
#include <opencv2/xobjdetect.hpp>
#endif
#include <opencv2/imgproc.hpp>
#include <fstream>
#include <iostream>
int main(int argc, char** argv) {
    if (argc != 3) return 1;
    const int w = std::stoi(argv[1]), h = std::stoi(argv[2]);
    cv::CascadeClassifier detector(CASCADE);
    if (detector.empty()) return 2;
    std::ifstream input("faces.gray",std::ios::binary);
    cv::Mat image(h, w, CV_8UC1);
    bool first = true;
    std::cout << "[";
    while (input.read((char*)image.data,w*h)) {
        cv::equalizeHist(image, image);
        std::vector<cv::Rect> faces;
        detector.detectMultiScale(image,faces,1.12,5,0,cv::Size(22,22));
        cv::Rect best;
        for(auto r : faces) if (r.area() > best.area()) best = r;
        if(!first) std::cout << ",";
        first=false;
        if(best.area())
            std::cout << "[" << (best.x+best.width*0.5)/w << "," << (best.y+best.height*0.55)/h << "]";
        else std::cout << "null";
    }
    std::cout << "]\n";
}
