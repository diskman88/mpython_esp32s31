/*
 * SPDX-FileCopyrightText: 2026 Labplus
 * SPDX-License-Identifier: Apache-2.0
 */
#include "face_recognizer.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <new>
#include "psa/crypto.h"

namespace esp_vision {

// These postprocessors access outputs by name and assume fixed tensor layouts.
// Validate once, before parsing a file from the user-controlled filesystem.
bool FaceRecognizer::accepts(int slot, const uint8_t *data, size_t size)
{
    // ESP-DL 6d3c4da1, models/p4 (also used for ESP32-S31).
    static const struct {
        int slot;
        size_t bytes;
        uint8_t sha256[32];
    } models[] = {
        // human_face_detect_msr_s8_v1.espdl
        {
            0, 61248, {
                0x2b, 0xba, 0xaf, 0x17, 0xf3, 0x9c, 0xe9, 0xee,
                0x54, 0x7a, 0xbf, 0x5f, 0xfd, 0xc6, 0xd8, 0xfc,
                0xd1, 0x84, 0x40, 0x09, 0xa0, 0xd2, 0x68, 0x78,
                0xd7, 0xbf, 0xb3, 0x34, 0x51, 0xf1, 0x62, 0x11,
            }
        },
        // human_face_detect_mnp_s8_v1.espdl
        {
            1, 129968, {
                0x5b, 0x7f, 0xed, 0xcf, 0xf5, 0x9d, 0xbe, 0x69,
                0xd1, 0x93, 0x5d, 0x6d, 0x20, 0x6b, 0xf3, 0x71,
                0xfc, 0x18, 0xb5, 0xdd, 0x91, 0x76, 0x32, 0x0e,
                0xf6, 0x9c, 0x9f, 0x05, 0xee, 0x83, 0xaf, 0x55,
            }
        },
        // human_face_feat_mfn_s8_v1.espdl
        {
            2, 1295200, {
                0xa9, 0x0c, 0xbb, 0x14, 0xdd, 0xc7, 0x31, 0x92,
                0x19, 0x31, 0x75, 0x15, 0x81, 0xdf, 0x9e, 0x5d,
                0xfa, 0x32, 0x35, 0x44, 0x35, 0xe5, 0xda, 0xf7,
                0xcf, 0xb4, 0xa5, 0xdd, 0x47, 0x05, 0x89, 0x45,
            }
        },
        // human_face_feat_mbf_s8_v1.espdl
        {
            2, 3522832, {
                0x0c, 0xd2, 0x62, 0x9f, 0x71, 0x11, 0xb8, 0x21,
                0xf4, 0x19, 0x53, 0x1d, 0x0d, 0x3f, 0xf3, 0x3d,
                0x81, 0x01, 0x83, 0x91, 0xfa, 0x57, 0x03, 0x9a,
                0xcd, 0x10, 0x22, 0xa4, 0x53, 0x1c, 0xfd, 0x48,
            }
        },
    };
    for (const auto &model : models) {
        if (model.slot == slot && model.bytes == size) {
            uint8_t hash[32];
            size_t length = 0;
            return psa_crypto_init() == PSA_SUCCESS &&
                   psa_hash_compute(PSA_ALG_SHA_256, data, size, hash, sizeof(hash), &length) == PSA_SUCCESS &&
                   length == sizeof(hash) && memcmp(hash, model.sha256, length) == 0;
        }
    }
    return false;
}

FaceRecognizer::FaceRecognizer(dl::Model *msr, dl::Model *mnp, dl::Model *feature, float threshold) :
    msr(msr), mnp(mnp), feature(feature), threshold(threshold), dimensions(feature->get_output()->get_size()),
    proposal_input(msr,
{
    0, 0, 0
}, {1, 1, 1}, true),
proposals(msr, &proposal_input, 0.5f, 0.5f, max_faces,
{{8, 8, 9, 9, {{16, 16}, {32, 32}}}, {16, 16, 9, 9, {{64, 64}, {128, 128}}}}),
crop_input(mnp, {0, 0, 0}, {1, 1, 1}, true),
faces(mnp, &crop_input, 0.5f, 0.5f, max_faces, {{1, 1, 0, 0, {{48, 48}}}}),
aligned_input(feature, {127.5f, 127.5f, 127.5f}, {127.5f, 127.5f, 127.5f}, true),
embedding(feature)
{
}

FaceRecognizer::~FaceRecognizer()
{
    for (auto &entry : entries) {
        delete[] entry.values;
    }
}

const std::list<dl::detect::result_t> &FaceRecognizer::detect(const dl::image::img_t &image)
{
    proposals.clear_result();
    proposal_input.preprocess(image);
    msr->run();
    proposals.postprocess();

    // MNP needs a square ROI per proposal. Suppress duplicates across all ROIs.
    faces.clear_result();
    for (auto &candidate : proposals.get_result(image.width, image.height)) {
        auto &b = candidate.box;
        const int side = std::max(b[2] - b[0], b[3] - b[1]);
        b[0] = (b[0] + b[2]) / 2 - side / 2;
        b[1] = (b[1] + b[3]) / 2 - side / 2;
        b[2] = b[0] + side;
        b[3] = b[1] + side;
        candidate.limit_box(image.width, image.height);
        if (b[2] <= b[0] || b[3] <= b[1]) {
            continue;
        }
        crop_input.preprocess(image, b);
        mnp->run();
        faces.postprocess();
    }
    faces.nms();
    return faces.get_result(image.width, image.height);
}

const float *FaceRecognizer::extract(const dl::image::img_t &image, const dl::detect::result_t &face)
{
    if (face.keypoint.size() != 10 || face.box[0] >= face.box[2] || face.box[1] >= face.box[3]) {
        return nullptr;
    }
    aligned_input.preprocess(image, face.keypoint);
    feature->run();
    auto *tensor = embedding.postprocess();
    const auto *values = static_cast<const float *>(tensor->data);
    float norm = 0;
    for (int i = 0; i < dimensions; ++i) {
        norm += values[i] * values[i];
    }
    // The postprocessor owns this normalized buffer until the next call.
    return (norm > 0.99f && norm < 1.01f) ? values : nullptr;
}

FaceRecognizer::Status FaceRecognizer::enroll(const dl::image::img_t &image, int id)
{
    Entry *slot = nullptr;
    for (auto &entry : entries) {
        if (entry.id == id) {
            return Status::duplicate;
        }
        if (!entry.id && !slot) {
            slot = &entry;
        }
    }
    if (!slot) {
        return Status::full;
    }
    const auto &found = detect(image);
    if (found.size() != 1) {
        return Status::single_face_required;
    }
    const float *values = extract(image, found.front());
    if (!values) {
        return Status::invalid_feature;
    }
    auto *copy = new (std::nothrow) float[dimensions];
    if (!copy) {
        return Status::no_memory;
    }
    memcpy(copy, values, dimensions * sizeof(float));
    *slot = {id, copy};
    return Status::ok;
}

bool FaceRecognizer::remove(int id)
{
    for (auto &entry : entries) {
        if (entry.id == id) {
            delete[] entry.values;
            entry = {};
            return true;
        }
    }
    return false;
}

FaceRecognizer::Status FaceRecognizer::recognize(const dl::image::img_t &image, Match *matches, int &count)
{
    count = 0;
    for (const auto &face : detect(image)) {
        if (count == max_faces) {
            break;
        }
        const auto &b = face.box;
        Match &match = matches[count++];
        match = {b[0], b[1], b[2] - b[0] + 1, b[3] - b[1] + 1, 0, 0};
        const float *values = nullptr;
        for (const auto &entry : entries) {
            if (!entry.id) {
                continue;
            }
            if (!values) {
                values = extract(image, face);
                if (!values) {
                    return Status::invalid_feature;
                }
            }
            float dot = 0;
            for (int i = 0; i < dimensions; ++i) {
                dot += values[i] * entry.values[i];
            }
            if (!match.id || dot > match.similarity) {
                match.similarity = dot;
                match.id = entry.id;
            }
        }
        match.similarity = std::clamp(match.similarity, -1.0f, 1.0f);
        if (match.similarity < threshold) {
            match.id = 0;
        }
    }
    return Status::ok;
}

} // namespace esp_vision
