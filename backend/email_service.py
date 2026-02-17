"""
Email notification service
"""

import os
import asyncio
import logging
import json
import base64
import io
from typing import Optional
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.image import MIMEImage
import aiosmtplib
import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

class EmailService:
    """Email notification service."""

    def __init__(self):
        self.smtp_server = os.getenv('SMTP_SERVER', 'smtp.gmail.com')
        self.smtp_port = int(os.getenv('SMTP_PORT', '587'))
        self.smtp_username = os.getenv('SMTP_USERNAME', '')
        self.smtp_password = os.getenv('SMTP_PASSWORD', '')
        self.from_email = os.getenv('FROM_EMAIL', self.smtp_username)
        self.to_email = os.getenv('TO_EMAIL', '')

        self.is_configured = all([
            self.smtp_server,
            self.smtp_username,
            self.smtp_password,
            self.to_email
        ])

        if not self.is_configured:
            logger.warning("Email service is not fully configured. Check environment variables.")

    async def send_discord_notification(self, webhook_url: str, object_class: str, camera_id: str,
                                        timestamp: str, details: Optional[dict] = None) -> bool:
        """Send Discord notification via webhook with optional attached image."""
        if not webhook_url:
            logger.warning("Missing Discord webhook URL - skipping Discord notification.")
            return False

        content = f"🚨 Detected **{object_class}** on camera **{camera_id}** at {timestamp}."
        if details:
            content += "\n\n**Details:**\n"
            for key, value in details.items():
                if key == 'frame':
                    continue
                elif key == 'confidence':
                    content += f"- Confidence: {value:.2%}\n"
                elif key == 'bbox':
                    content += f"- Position: x1={value[0]:.0f}, y1={value[1]:.0f}, x2={value[2]:.0f}, y2={value[3]:.0f}\n"
                else:
                    content += f"- {key}: {value}\n"

        try:
            async with httpx.AsyncClient() as client:
                if details and 'frame' in details:
                    try:
                        frame_base64 = details['frame']
                        frame_data = base64.b64decode(frame_base64)

                        data = {
                            'payload_json': json.dumps({
                                "content": content,
                                "username": "EventDetect",
                                "avatar_url": "https://i.imgur.com/4M34hi2.png"
                            })
                        }
                        files = {
                            'file': ('detection.jpg', frame_data, 'image/jpeg')
                        }
                        response = await client.post(webhook_url, data=data, files=files)
                    except Exception as e:
                        logger.warning(f"Failed to send image to Discord, sending without image: {e}")
                        payload = {
                            "content": content,
                            "username": "EventDetect",
                            "avatar_url": "https://i.imgur.com/4M34hi2.png"
                        }
                        response = await client.post(webhook_url, json=payload)
                else:
                    payload = {
                        "content": content,
                        "username": "EventDetect",
                        "avatar_url": "https://i.imgur.com/4M34hi2.png"
                    }
                    response = await client.post(webhook_url, json=payload)

                response.raise_for_status()
            logger.info(f"Sent Discord notification: {object_class} on {camera_id}")
            return True
        except httpx.HTTPStatusError as e:
            logger.error(f"HTTP error while sending Discord notification: {e.response.status_code}")
            return False
        except Exception as e:
            logger.error(f"Error while sending Discord notification: {e}")
            return False

    async def send_detection_notification(self, to_email: str, object_class: str, camera_id: str,
                                        timestamp: str, details: Optional[dict] = None) -> bool:
        """Send object-detection email with optional attached image."""
        if not to_email:
            logger.warning("Missing recipient email - skipping send")
            return False

        if not self.is_configured:
            logger.warning("Email service is not configured - skipping send")
            return False

        try:
            subject = f"🚨 Detected {object_class} - {camera_id}"

            html_body = f"""
            <html>
                <body>
                    <h2>Detection event in the monitoring system</h2>
                    <p><strong>Object:</strong> {object_class}</p>
                    <p><strong>Camera:</strong> {camera_id}</p>
                    <p><strong>Time:</strong> {timestamp}</p>

                    {self._format_details_html(details) if details else ''}

                    {self._format_frame_html(details) if details and 'frame' in details else ''}

                    <hr>
                    <p><small>Automatically generated by EventDetect</small></p>
                </body>
            </html>
            """

            text_body = f"""
Detection event in the monitoring system

Object: {object_class}
Camera: {camera_id}
Time: {timestamp}

{self._format_details_text(details) if details else ''}

---
Automatically generated by EventDetect
            """

            message = MIMEMultipart("related")
            message_alternative = MIMEMultipart("alternative")
            message.attach(message_alternative)

            message["Subject"] = subject
            message["From"] = self.from_email
            message["To"] = to_email

            text_part = MIMEText(text_body, "plain")
            html_part = MIMEText(html_body, "html")

            message_alternative.attach(text_part)
            message_alternative.attach(html_part)

            if details and 'frame' in details:
                try:
                    frame_base64 = details['frame']
                    frame_data = base64.b64decode(frame_base64)
                    frame_image = MIMEImage(frame_data, name="detection.jpg")
                    frame_image.add_header('Content-ID', '<frame>')
                    frame_image.add_header('Content-Disposition', 'inline', filename='detection.jpg')
                    message.attach(frame_image)
                except Exception as e:
                    logger.warning(f"Failed to attach image to email: {e}")

            await aiosmtplib.send(
                message,
                hostname=self.smtp_server,
                port=self.smtp_port,
                start_tls=True,
                username=self.smtp_username,
                password=self.smtp_password,
            )

            logger.info(f"Sent email notification: {object_class} on {camera_id}")
            return True

        except Exception as e:
            logger.error(f"Error while sending email: {e}")
            return False

    def _format_details_html(self, details: dict) -> str:
        """Format details as HTML."""
        html = "<h3>Details:</h3><ul>"

        for key, value in details.items():
            if key == 'frame':
                continue
            elif key == 'confidence':
                html += f"<li><strong>Confidence:</strong> {value:.2%}</li>"
            elif key == 'bbox':
                html += f"<li><strong>Position:</strong> x1={value[0]:.0f}, y1={value[1]:.0f}, x2={value[2]:.0f}, y2={value[3]:.0f}</li>"
            else:
                html += f"<li><strong>{key}:</strong> {value}</li>"

        html += "</ul>"
        return html

    def _format_frame_html(self, details: dict) -> str:
        """Format image for HTML inline embedding."""
        if not details or 'frame' not in details:
            return ""

        try:
            return "<h3>Detection frame:</h3><img src='cid:frame' style='max-width: 100%; height: auto; border: 1px solid #ccc; border-radius: 4px;' />"
        except Exception as e:
            logger.warning(f"Failed to format image as HTML: {e}")
            return ""

    def _format_details_text(self, details: dict) -> str:
        """Format details as plain text."""
        text = "Details:\n"

        for key, value in details.items():
            if key == 'frame':
                text += "\n[Detection image attached to message]\n"
            elif key == 'confidence':
                text += f"- Confidence: {value:.2%}\n"
            elif key == 'bbox':
                text += f"- Position: x1={value[0]:.0f}, y1={value[1]:.0f}, x2={value[2]:.0f}, y2={value[3]:.0f}\n"
            else:
                text += f"- {key}: {value}\n"

        return text

email_service = EmailService()

