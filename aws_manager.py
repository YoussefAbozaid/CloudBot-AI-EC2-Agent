"""AWS EC2 operations for CloudBot.

The LLM never calls create/terminate directly. These write operations are only
called by app.py after the user explicitly confirms a pending action.
"""

from __future__ import annotations

import re
import time
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError, WaiterError

from config import (
    ALLOWED_INSTANCE_TYPES,
    AMI_ID,
    AMI_NAME_FILTER,
    AWS_REGION,
    OWNER_TAG,
)


class CloudBotError(Exception):
    """A safe, user-displayable CloudBot error."""


class CloudBotAWS:
    def __init__(self, region_name: str = AWS_REGION):
        self.region = region_name
        self.session = boto3.Session(region_name=self.region)
        self.ec2 = self.session.client("ec2")
        self.sts = self.session.client("sts")
        self._network_cache: dict[str, str] | None = None
        self._ami_cache: str | None = None

    def get_identity(self) -> dict[str, str]:
        """Check that the current temporary AWS credentials work."""
        try:
            identity = self.sts.get_caller_identity()
            return {
                "account": identity.get("Account", "unknown"),
                "arn": identity.get("Arn", "unknown"),
                "region": self.region,
            }
        except (ClientError, BotoCoreError) as exc:
            raise CloudBotError(self._friendly_aws_error(exc)) from exc

    @staticmethod
    def _friendly_aws_error(exc: Exception) -> str:
        if isinstance(exc, ClientError):
            code = exc.response.get("Error", {}).get("Code", "AWS error")
            message = exc.response.get("Error", {}).get("Message", str(exc))
            if code in {"ExpiredToken", "InvalidClientTokenId", "UnrecognizedClientException"}:
                return "AWS credentials are missing or expired. Copy fresh AWS CLI credentials from AWS Academy and set the three AWS environment variables again."
            if code in {"UnauthorizedOperation", "AccessDenied", "AccessDeniedException"}:
                return f"AWS Academy denied this operation ({code}). Check the Learner Lab permissions and make sure the lab is running. Details: {message}"
            return f"AWS returned {code}: {message}"
        return f"Could not communicate with AWS: {exc}"

    def _get_latest_al2023_ami(self) -> str:
        if AMI_ID:
            return AMI_ID
        if self._ami_cache:
            return self._ami_cache

        try:
            response = self.ec2.describe_images(
                Owners=["amazon"],
                Filters=[
                    {"Name": "name", "Values": [AMI_NAME_FILTER]},
                    {"Name": "state", "Values": ["available"]},
                    {"Name": "architecture", "Values": ["x86_64"]},
                    {"Name": "root-device-type", "Values": ["ebs"]},
                    {"Name": "virtualization-type", "Values": ["hvm"]},
                ],
            )
            images = response.get("Images", [])
            if not images:
                raise CloudBotError(
                    "Could not find an Amazon Linux 2023 x86_64 AMI in this region. "
                    "Set AMI_ID in your .env file to a valid AMI ID for the selected region."
                )
            newest = max(images, key=lambda item: item.get("CreationDate", ""))
            self._ami_cache = newest["ImageId"]
            return self._ami_cache
        except CloudBotError:
            raise
        except (ClientError, BotoCoreError) as exc:
            raise CloudBotError(self._friendly_aws_error(exc)) from exc

    def _get_default_network(self) -> dict[str, str]:
        """Use the default VPC, an available subnet and its default security group."""
        if self._network_cache:
            return self._network_cache

        try:
            vpcs = self.ec2.describe_vpcs(
                Filters=[{"Name": "is-default", "Values": ["true"]}]
            ).get("Vpcs", [])
            if not vpcs:
                raise CloudBotError(
                    "No default VPC was found in this AWS region. Create/choose a VPC and "
                    "subnet in the AWS Console, then update aws_manager.py to use their IDs."
                )
            vpc_id = vpcs[0]["VpcId"]

            subnets = self.ec2.describe_subnets(
                Filters=[
                    {"Name": "vpc-id", "Values": [vpc_id]},
                    {"Name": "state", "Values": ["available"]},
                ]
            ).get("Subnets", [])
            if not subnets:
                raise CloudBotError("The default VPC has no available subnet.")

            # Prefer a default subnet with the most free private IPv4 addresses.
            subnets.sort(
                key=lambda item: (
                    bool(item.get("DefaultForAz", False)),
                    int(item.get("AvailableIpAddressCount", 0)),
                ),
                reverse=True,
            )
            subnet_id = subnets[0]["SubnetId"]

            groups = self.ec2.describe_security_groups(
                Filters=[
                    {"Name": "vpc-id", "Values": [vpc_id]},
                    {"Name": "group-name", "Values": ["default"]},
                ]
            ).get("SecurityGroups", [])
            if not groups:
                raise CloudBotError("Could not find the default security group for the default VPC.")

            self._network_cache = {
                "vpc_id": vpc_id,
                "subnet_id": subnet_id,
                "security_group_id": groups[0]["GroupId"],
            }
            return self._network_cache
        except CloudBotError:
            raise
        except (ClientError, BotoCoreError) as exc:
            raise CloudBotError(self._friendly_aws_error(exc)) from exc

    @staticmethod
    def _validate_instance_type(instance_type: str) -> None:
        if instance_type not in ALLOWED_INSTANCE_TYPES:
            allowed = ", ".join(ALLOWED_INSTANCE_TYPES)
            raise CloudBotError(
                f"Instance type '{instance_type}' is not allowed. Allowed micro/small types: {allowed}."
            )

    @staticmethod
    def _clean_purpose(purpose: str) -> str:
        cleaned = re.sub(r"[^A-Za-z0-9 _.-]", "", (purpose or "testing")).strip()
        return (cleaned or "testing")[:180]

    def build_create_tags(self, purpose: str) -> list[dict[str, str]]:
        safe_purpose = self._clean_purpose(purpose)
        return [
            {"Key": "Project", "Value": "CloudBot"},
            {"Key": "ManagedBy", "Value": "CloudBot"},
            {"Key": "Owner", "Value": OWNER_TAG[:128]},
            {"Key": "Purpose", "Value": safe_purpose},
        ]

    def get_managed_instance(self, instance_id: str) -> dict[str, Any]:
        """Fetch and verify that the instance has CloudBot ownership tags."""
        instance_id = (instance_id or "").strip()
        if not re.fullmatch(r"i-[0-9a-fA-F]{8,17}", instance_id):
            raise CloudBotError("Please provide one valid EC2 instance ID, such as i-0123456789abcdef0.")

        try:
            response = self.ec2.describe_instances(InstanceIds=[instance_id])
            instances = [
                instance
                for reservation in response.get("Reservations", [])
                for instance in reservation.get("Instances", [])
            ]
            if not instances:
                raise CloudBotError(f"Instance {instance_id} was not found.")
            instance = instances[0]
            tags = {tag["Key"]: tag["Value"] for tag in instance.get("Tags", [])}
            if tags.get("Project") != "CloudBot" or tags.get("ManagedBy") != "CloudBot":
                raise CloudBotError(
                    "For safety, CloudBot can terminate only instances that it created and tagged itself."
                )
            state = instance.get("State", {}).get("Name", "unknown")
            if state in {"terminated", "shutting-down"}:
                raise CloudBotError(f"Instance {instance_id} is already {state}.")

            return {
                "instance_id": instance_id,
                "instance_type": instance.get("InstanceType", "unknown"),
                "state": state,
                "public_ip": instance.get("PublicIpAddress") or "Not assigned",
                "private_ip": instance.get("PrivateIpAddress") or "Not available",
                "purpose": tags.get("Purpose", "Not specified"),
                "owner": tags.get("Owner", "Not specified"),
            }
        except CloudBotError:
            raise
        except (ClientError, BotoCoreError) as exc:
            raise CloudBotError(self._friendly_aws_error(exc)) from exc

    def create_instance(self, instance_type: str, purpose: str) -> dict[str, Any]:
        """Create exactly one tagged EC2 instance. Call only after confirmation."""
        self._validate_instance_type(instance_type)
        ami_id = self._get_latest_al2023_ami()
        network = self._get_default_network()
        tags = self.build_create_tags(purpose)

        try:
            response = self.ec2.run_instances(
                ImageId=ami_id,
                InstanceType=instance_type,
                MinCount=1,
                MaxCount=1,  # Hard guardrail: never launch more than one instance.
                NetworkInterfaces=[
                    {
                        "DeviceIndex": 0,
                        "SubnetId": network["subnet_id"],
                        "Groups": [network["security_group_id"]],
                        "AssociatePublicIpAddress": True,
                        "DeleteOnTermination": True,
                    }
                ],
                MetadataOptions={"HttpEndpoint": "enabled", "HttpTokens": "required"},
                TagSpecifications=[
                    {"ResourceType": "instance", "Tags": tags},
                    {"ResourceType": "volume", "Tags": tags},
                ],
            )
            created = response.get("Instances", [])
            if len(created) != 1:
                raise CloudBotError(
                    "AWS did not return exactly one created instance. Check the EC2 console before retrying."
                )
            instance_id = created[0]["InstanceId"]

            # Wait briefly for the instance to enter running state and receive its IP.
            try:
                self.ec2.get_waiter("instance_running").wait(
                    InstanceIds=[instance_id],
                    WaiterConfig={"Delay": 5, "MaxAttempts": 24},
                )
            except WaiterError:
                # The instance may still be starting; keep the ID and report its current state.
                pass

            details: dict[str, Any] = {}
            for _ in range(6):
                try:
                    details = self.get_managed_instance(instance_id)
                except CloudBotError:
                    details = {"instance_id": instance_id, "state": "pending"}
                if details.get("public_ip") and details.get("public_ip") != "Not assigned":
                    break
                time.sleep(3)

            return {
                "instance_id": instance_id,
                "instance_type": instance_type,
                "state": details.get("state", "pending"),
                "public_ip": details.get("public_ip", "Not assigned yet"),
                "private_ip": details.get("private_ip", "Not available yet"),
                "ami_id": ami_id,
                "region": self.region,
                "tags": {item["Key"]: item["Value"] for item in tags},
            }
        except CloudBotError:
            raise
        except (ClientError, BotoCoreError) as exc:
            raise CloudBotError(self._friendly_aws_error(exc)) from exc

    def terminate_instance(self, instance_id: str) -> dict[str, str]:
        """Terminate exactly one CloudBot-tagged instance. Call only after confirmation."""
        instance = self.get_managed_instance(instance_id)
        try:
            response = self.ec2.terminate_instances(InstanceIds=[instance_id])
            state = "shutting-down"
            changes = response.get("TerminatingInstances", [])
            if changes:
                state = changes[0].get("CurrentState", {}).get("Name", state)
            return {
                "instance_id": instance_id,
                "previous_state": instance.get("state", "unknown"),
                "current_state": state,
                "message": "Termination request accepted by AWS. The instance may take a short time to reach terminated state.",
            }
        except (ClientError, BotoCoreError) as exc:
            raise CloudBotError(self._friendly_aws_error(exc)) from exc
