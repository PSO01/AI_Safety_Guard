from detector.video_analyzer import aggregate_worker_statistics

test_history = [
    {
        "frame": 0,
        "people": [
            {
                "worker_id": 1,
                "helmet": "WORN",
                "vest": "WORN",
                "status": "NORMAL"
            }
        ]
    },
    {
        "frame": 1,
        "people": [
            {
                "worker_id": 1,
                "helmet": "WORN",
                "vest": "WORN",
                "status": "NORMAL"
            }
        ]
    },
    {
        "frame": 2,
        "people": [
            {
                "worker_id": 1,
                "helmet": "UNKNOWN",
                "vest": "WORN",
                "status": "UNCERTAIN"
            }
        ]
    },
    {
        "frame": 3,
        "people": [
            {
                "worker_id": 1,
                "helmet": "NOT_WORN",
                "vest": "WORN",
                "status": "WARNING"
            }
        ]
    },
    {
        "frame": 4,
        "people": [
            {
                "worker_id": 1,
                "helmet": "WORN",
                "vest": "WORN",
                "status": "NORMAL"
            }
        ]
    }
]

result = aggregate_worker_statistics(test_history)

print("전체 작업자:", result["total_workers"])
print("안전 현황:", result["status_counts"])

for worker in result["workers"]:
    print(worker)