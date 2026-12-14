
from granite_client import create_granite_model


def main():
    print("Connecting to IBM Granite...")

    model = create_granite_model()

    response = model.chat(
        messages=[
            {
                "role": "user",
                "content": "Suggest one simple Indian rice recipe in two sentences."
            }
        ]
    )

    answer = response["choices"][0]["message"]["content"]

    print("\nGranite response:")
    print(answer)


if __name__ == "__main__":
    main()
