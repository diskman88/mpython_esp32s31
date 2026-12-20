/*
 * SPDX-FileCopyrightText: 2026 Labplus
 * SPDX-License-Identifier: Apache-2.0
 */
#pragma once

#include "dl_detect_mnp_postprocessor.hpp"
#include "dl_detect_msr_postprocessor.hpp"
#include "dl_feat_image_preprocessor.hpp"
#include "dl_feat_postprocessor.hpp"

namespace esp_vision {

// The binding owns the three models and their backing stores for our whole lifetime.
class FaceRecognizer {
public:
    static constexpr int max_faces = 10;
    static constexpr int capacity = 16;
    struct Match {
        int x, y, w, h;
        int id; // Zero denotes unknown.
        float similarity;
    };
    enum class Status { ok, duplicate, full, single_face_required, invalid_feature, no_memory };

    static bool accepts(int slot, const uint8_t *data, size_t size);
    FaceRecognizer(dl::Model *msr, dl::Model *mnp, dl::Model *feature, float threshold);
    ~FaceRecognizer();
    FaceRecognizer(const FaceRecognizer &) = delete;
    FaceRecognizer &operator=(const FaceRecognizer &) = delete;
    Status enroll(const dl::image::img_t &image, int id);
    Status recognize(const dl::image::img_t &image, Match *matches, int &count);
    bool remove(int id);
    int id_at(int index) const
    {
        return entries[index].id;
    }

private:
    struct Entry {
        int id;
        float *values;
    };
    Entry entries[capacity] = {};
    dl::Model *msr;
    dl::Model *mnp;
    dl::Model *feature;
    const float threshold;
    const int dimensions;
    dl::image::ImagePreprocessor proposal_input;
    dl::detect::MSRPostprocessor proposals;
    dl::image::ImagePreprocessor crop_input;
    dl::detect::MNPPostprocessor faces;
    dl::image::FeatImagePreprocessor aligned_input;
    dl::feat::FeatPostprocessor embedding;

    const std::list<dl::detect::result_t> &detect(const dl::image::img_t &image);
    const float *extract(const dl::image::img_t &image, const dl::detect::result_t &face);
};

} // namespace esp_vision
