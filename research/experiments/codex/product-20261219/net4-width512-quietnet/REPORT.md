# Test 12 | Independent quiet-move policy

Codex 18 Dec 2026 UTC. Local, no shipping or promotion. Negative screen. See PLAN.md, data.json, result.json, verified.log, metrics.json and predict.npz. The original 512 value path never changed.

Using the existing sibling net4-data-rebuild .venv/Scripts/python.exe as python312 and system 3.14 as python, reproduce in a fresh folder.

    python312 -B -m ziglang c++ -std=c++20 -O3 -DNDEBUG -march=native -fconstexpr-steps=100000000 -I../net4-data-rebuild/upstream/data_loader/cpp/lib extract.cpp -o extract.exe
    python -B build.py
    python312 -B train.py
    python -B score.py
    python312 -B verify.py

The initial 0-04 pilot used the identical executable with 1048576 rows, 3153621 seen, no invalid moves. Reuse was verified by build.py. The other slices used its driver. The first scoring attempt indexed padded moves as a1 occupants. Remapped padding to safe indices, still masked, and reran scoring only. No retraining or optimization on the evaluation set. File hashes and optimizer end state verified. The trainer accepts pause.request and --resume at saved state. Remove the request before resuming.

25,165,824 training rows x4, 98,304 validation, all slice hashes checked, 3084 independent samples matched python-chess including each alternative and actual move. Trained on GTX 1660 for 12288 updates. Deployed export d6faa166250bc5edb3ad9746f4aeb1db3b50e47b87f192947e0719b53d0dadb9. Quantization using 2048x input and 1024x head changed top one from 19.8385% to 19.8273%, top three 42.55% out of an average 31.27 options. NLL 2.71948. Below the planned 20% top-one.

Transfer at depth >=2 and >=14 men over 18,844 recorded cutoffs. First match credits ties fractionally. Current ordering matched 68.00% first, the standalone policy 26.65%, the fixed blend preserving killer/counter priority and adding 900 history points per logit within four of best 68.26%. The policy located the later successful move in its top three on 50.62% of 5737 late cases and first on 24.09%. The blend improved late top three from 63.27% to 67.27%, first from approximately zero to 1.22%. It reduced retention of early successes from 97.76% to 97.60%. The recorded first cutoff is selected by current order, which biases this comparison. Alternatives that would also work are unobserved. Fits here do not establish search savings. No engine or game claim. Park this model given cost, the predeclared gate, and prior independent ordering work. A direct policy target from uncensored search outcomes remains a different hypothesis.
