# Automated EC2 Shutdown Using AWS CloudWatch, EventBridge & Lambda

## Project Overview

This project implements an event-driven AWS automation solution to reduce unnecessary EC2 compute costs.

The automation monitors EC2 CPU utilization using Amazon CloudWatch. When CPU utilization remains below 5% for 30 consecutive minutes, a CloudWatch alarm changes its state to `ALARM`.

Amazon EventBridge captures this alarm state-change event and triggers an AWS Lambda function.

The Lambda function, developed using Python and Boto3, validates the alarm, identifies the EC2 instance, checks its `AutoStop=Yes` tag and automatically stops the instance.

## Problem Statement

EC2 instances used for development and testing environments may remain running even when they are not actively required.

This can result in unnecessary infrastructure costs.

The objective of this project is to automate EC2 shutdown based on CPU utilization while ensuring that only explicitly eligible instances are stopped.

## Architecture

```text
             Amazon EC2
                  |
                  |
          CPU Utilization Metric
                  |
                  v
          Amazon CloudWatch
                  |
          CPU < 5% for 30 min
                  |
                  v
          CloudWatch Alarm
             State: ALARM
                  |
                  v
           Amazon EventBridge
             Event Pattern
                  |
                  v
          AWS Lambda Function
             Python + Boto3
                  |
          Validate Alarm Event
                  |
          Retrieve Instance ID
                  |
          Check AutoStop=Yes Tag
                  |
          Verify Instance State
                  |
                  v
           EC2 StopInstances
                  |
                  v
            EC2 STOPPED
```

## AWS Services Used

| Service | Purpose |
|---|---|
| Amazon EC2 | Virtual machine targeted for automatic shutdown |
| Amazon CloudWatch | Collects EC2 CPU metrics |
| CloudWatch Alarm | Detects sustained low CPU utilization |
| Amazon EventBridge | Matches alarm state-change events and invokes Lambda |
| AWS Lambda | Executes the automation logic |
| AWS IAM | Provides permissions to the Lambda function |
| Amazon CloudWatch Logs | Stores Lambda execution logs |
| Python | Implements automation logic |
| Boto3 | Python SDK for AWS API operations |

## Implementation Details

### 1. EC2 Instance Configuration

Created an EC2 instance for testing.

Configured the following tag:

| Key | Value |
|---|---|
| Name | lambda instance |
| AutoStop | Yes |

The `AutoStop=Yes` tag identifies instances eligible for automatic shutdown.

The Lambda function checks this tag before stopping an instance.

### 2. IAM Role Configuration

Created the Lambda execution role:

`LambdaEC2IdleStopRole`

Trust relationship:

- Trusted service: AWS Lambda
- Principal: `lambda.amazonaws.com`
- Action: `sts:AssumeRole`

Attached permissions for:

- AWSLambdaBasicExecutionRole
- CloudWatchReadOnlyAccess
- AmazonEC2ReadOnlyAccess
- Custom EC2 Stop permission

Custom policy action:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ec2:StopInstances"
      ],
      "Resource": "*"
    }
  ]
}
```

Note: The above broad resource permission was used for this learning implementation. Production deployments should follow least-privilege IAM practices.

### 3. CloudWatch Alarm Configuration

Created the metric alarm:

`EC2-CPU-Idle-Alarm`

Configuration:

| Setting | Value |
|---|---|
| Namespace | AWS/EC2 |
| Metric | CPUUtilization |
| Dimension | InstanceId |
| Statistic | Average |
| Period | 5 minutes |
| Threshold | Less than 5% |
| Evaluation periods | 6 |
| Datapoints to alarm | 6 out of 6 |
| Missing data | Treat as missing |

The alarm evaluates six consecutive five-minute datapoints.

Calculation:

`5 minutes × 6 datapoints = 30 minutes`

When all six datapoints are below the configured threshold, the alarm transitions to `ALARM`.

### 4. EventBridge Rule Configuration

Created the EventBridge rule:

`EC2-Idle-Stop-Rule`

Event pattern:

```json
{
  "source": [
    "aws.cloudwatch"
  ],
  "detail-type": [
    "CloudWatch Alarm State Change"
  ],
  "detail": {
    "alarmName": [
      "EC2-CPU-Idle-Alarm"
    ],
    "state": {
      "value": [
        "ALARM"
      ]
    }
  }
}
```

Target:

`StopEC2OnIdle`

EventBridge receives CloudWatch alarm state-change events and evaluates them against this event pattern.

When the event matches, EventBridge invokes the configured Lambda target.

The Lambda resource-based permission allows EventBridge to invoke the function.

### 5. AWS Lambda Configuration

Function name:

`StopEC2OnIdle`

Runtime:

`Python 3.12`

Handler:

`lambda_function.lambda_handler`

Execution role:

`LambdaEC2IdleStopRole`

The Lambda function performs the following operations:

1. Receives the EventBridge event.
2. Validates the event source and event type.
3. Checks the alarm name and state.
4. Retrieves CloudWatch alarm configuration.
5. Extracts the EC2 InstanceId from alarm dimensions.
6. Retrieves EC2 instance details.
7. Checks the `AutoStop=Yes` tag.
8. Verifies that the instance is running.
9. Calls the EC2 StopInstances API.
10. Records execution information in CloudWatch Logs.

### 6. Python and Boto3 Operations

The implementation uses Boto3 clients for CloudWatch and EC2.

Important API methods:

| Method | Purpose |
|---|---|
| `describe_alarms()` | Retrieves alarm configuration |
| `describe_instances()` | Retrieves EC2 instance details and tags |
| `stop_instances()` | Submits the EC2 stop request |

The function includes event validation, resource validation and exception logging.

### 7. Monitoring and Logging

Lambda execution logs are available in:

`/aws/lambda/StopEC2OnIdle`

The logs help verify:

- Event received by Lambda
- Alarm name
- EC2 Instance ID
- Tag validation
- EC2 stop request

EventBridge monitoring can be used to inspect:

- MatchedEvents
- Invocations
- FailedInvocations

## End-to-End Workflow

1. EC2 instance runs in AWS.
2. CloudWatch collects CPU utilization metrics.
3. CPU remains below 5% for 30 minutes.
4. CloudWatch alarm changes to `ALARM`.
5. CloudWatch publishes an alarm state-change event.
6. EventBridge receives and matches the event.
7. EventBridge invokes the Lambda function.
8. Lambda validates the alarm and EC2 resource.
9. Lambda checks the `AutoStop=Yes` tag.
10. Boto3 submits the EC2 stop request.
11. EC2 transitions to the `Stopped` state.
12. CloudWatch Logs records the execution.

## Testing and Validation

The following validations were performed:

- EC2 instance tag verification.
- IAM execution role and permissions verification.
- CloudWatch alarm configuration verification.
- EventBridge event pattern verification.
- Lambda function execution verification.
- CloudWatch Logs inspection.
- EventBridge matched events and invocations verification.
- Successful end-to-end EC2 automatic shutdown.

**Final Result:** Successfully automated the EC2 shutdown workflow based on sustained low CPU utilization.

## Security and Production Considerations

This project is a learning implementation. Before using a similar solution in production:

- Apply least-privilege IAM permissions.
- Exclude critical production instances.
- Use explicit resource tags and allowlists.
- Consider application health and traffic, not only CPU utilization.
- Configure suitable error handling, retries and dead-letter queues.
- Add notifications for successful and failed automation.
- Account for Auto Scaling Group behavior.
- Validate the impact on workloads before enabling automatic shutdown.

Low CPU utilization alone does not prove that an application is unused.

## Cost Optimization

Stopping an EC2 instance reduces its compute charges while it remains stopped.

However, other resources such as EBS volumes, snapshots and certain associated resources may continue to incur charges.

## Key Learning Outcomes

- AWS event-driven architecture
- CloudWatch metrics and metric alarms
- EventBridge rules and event patterns
- AWS Lambda automation
- Python scripting with Boto3
- IAM roles, trust policies and permissions
- CloudWatch Logs and troubleshooting
- AWS infrastructure cost optimization

## Technologies

`AWS` `EC2` `CloudWatch` `EventBridge` `Lambda` `IAM` `Python` `Boto3`

## Author

Add your name and GitHub profile here.

## Disclaimer

This project was implemented as a hands-on AWS DevOps learning exercise. Always validate automation behavior and permissions before applying it to production infrastructure.
# aws-ec2-idle-shutdown-automation
