from django.core.mail.backends.console import EmailBackend as ConsolaDeDjango

class EmailBackend(ConsolaDeDjango):
    def write_message(self, message):
        self.stream.write(
            f"Para: {', '.join(message.to)}\n"
            f"Asunto: {message.subject}\n\n"
            f"{message.body}\n"
        )
        self.stream.write("-" * 79 + "\n")