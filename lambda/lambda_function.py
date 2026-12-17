
import boto3
import json
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

cloudwatch = boto3.client("cloudwatch")
ec2 = boto3.client("ec2")


def lambda_handler(event, context):

    logger.info("Received Event: %s", json.dumps(event))

    try:
        # 1. Validate event source
        if event.get("source") != "aws.cloudwatch":
            return {
                "status": "IGNORED",
                "reason": "Invalid event source"
            }

        # 2. Validate event type
        if event.get("detail-type") != "CloudWatch Alarm State Change":
            return {
                "status": "IGNORED",
                "reason": "Invalid event type"
            }

        detail = event.get("detail", {})
        alarm_name = detail.get("alarmName")
        alarm_state = detail.get("state", {}).get("value")

        # 3. Validate alarm name and state
        if alarm_name != "EC2-CPU-Idle-Alarm":
            return {
                "status": "IGNORED",
                "reason": "Unexpected alarm"
            }

        if alarm_state != "ALARM":
            return {
                "status": "IGNORED",
                "reason": "Alarm is not ALARM"
            }

        logger.info("Alarm Name: %s", alarm_name)

        # 4. Retrieve CloudWatch alarm details
        response = cloudwatch.describe_alarms(
            AlarmNames=[alarm_name]
        )

        alarms = response.get("MetricAlarms", [])

        if not alarms:
            raise ValueError("Metric alarm not found")

        alarm = alarms[0]

        if alarm.get("Namespace") != "AWS/EC2":
            raise ValueError("Not an EC2 metric alarm")

        if alarm.get("MetricName") != "CPUUtilization":
            raise ValueError("Alarm is not monitoring CPUUtilization")

        # 5. Extract EC2 Instance ID
        instance_id = None

        for dimension in alarm.get("Dimensions", []):
            if dimension.get("Name") == "InstanceId":
                instance_id = dimension.get("Value")
                break

        if not instance_id:
            raise ValueError("EC2 InstanceId not found")

        logger.info("EC2 Instance ID: %s", instance_id)

        # 6. Retrieve EC2 instance details
        response = ec2.describe_instances(
            InstanceIds=[instance_id]
        )

        instances = [
            instance
            for reservation in response.get("Reservations", [])
            for instance in reservation.get("Instances", [])
        ]

        if not instances:
            raise ValueError("EC2 instance not found")

        instance = instances[0]

        # 7. Validate AutoStop tag
        tags = {
            tag["Key"]: tag["Value"]
            for tag in instance.get("Tags", [])
        }

        if tags.get("AutoStop") != "Yes":
            logger.warning("AutoStop tag is not Yes")

            return {
                "status": "SKIPPED",
                "reason": "AutoStop tag is not Yes",
                "instanceId": instance_id
            }

        # 8. Verify instance state
        instance_state = instance["State"]["Name"]

        if instance_state != "running":
            return {
                "status": "SKIPPED",
                "reason": f"Instance state is {instance_state}",
                "instanceId": instance_id
            }

        # 9. Stop EC2 instance
        ec2.stop_instances(
            InstanceIds=[instance_id]
        )

        logger.info(
            "EC2 stop request successfully submitted: %s",
            instance_id
        )

        return {
            "status": "SUCCESS",
            "stopped": instance_id,
            "alarmName": alarm_name
        }

    except Exception:
        logger.exception("Lambda execution failed")
        raise
